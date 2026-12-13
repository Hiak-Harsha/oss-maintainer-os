"""Repository Intelligence & Contribution Readiness API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import ActionLevel, TokenVault, get_current_actor, get_token_vault
from app.db.session import get_db
from app.integrations.github_client import GitHubClient
from app.models.repository import ReadinessAssessment, Repository, RepositoryScan, SecurityFinding
from app.modules.intelligence.scanner import run_repository_scan
from app.modules.readiness.auditor import evaluate_readiness
from app.modules.registry.service import record_audit_event, resolve_github_token

router = APIRouter(tags=["intelligence"])


class RepositoryScanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    scan_source: str
    detected_stacks: list[str]
    structure_summary: dict[str, Any]
    quality_metrics: dict[str, Any]
    documentation_status: dict[str, Any]
    github_config_status: dict[str, Any]
    findings: list[dict[str, Any]]
    health_score: float
    created_at: datetime


class ReadinessAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    overall_score: float
    readiness_tier: str
    category_scores: dict[str, float]
    criteria_results: list[dict[str, Any]]
    critical_blockers: list[str]
    missing_docs: list[str]
    missing_automation: list[str]
    missing_policies: list[str]
    remediation_plan: list[dict[str, Any]]
    created_at: datetime


class SecurityFindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    source: str
    severity: str
    title: str
    description: str
    file_path: str | None
    line_number: int | None
    evidence: str | None
    remediation: str | None
    status: str


@router.post("/repositories/{repo_id}/scan", response_model=RepositoryScanOut)
async def scan_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> RepositoryScan:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    scan = await run_repository_scan(db, repo, client=client)
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.RECOMMEND,
        action_name="repository.scan",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
        details={"scan_id": scan.id, "health_score": scan.health_score},
    )
    db.commit()
    return scan


@router.get("/repositories/{repo_id}/scans", response_model=list[RepositoryScanOut])
def list_scans(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[RepositoryScan]:
    return list(
        db.scalars(
            select(RepositoryScan)
            .where(RepositoryScan.repository_id == repo_id)
            .order_by(RepositoryScan.id.desc())
            .limit(10)
        )
    )


@router.post("/repositories/{repo_id}/readiness", response_model=ReadinessAssessmentOut)
async def assess_readiness(
    repo_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> ReadinessAssessment:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo_id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    if not latest_scan:
        token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
        client = GitHubClient(token=token, base_url=settings.github_api_url)
        latest_scan = await run_repository_scan(db, repo, client=client)

    assessment = evaluate_readiness(db, repo, latest_scan)
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.RECOMMEND,
        action_name="repository.readiness",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
        details={"overall_score": assessment.overall_score, "tier": assessment.readiness_tier},
    )
    db.commit()
    return assessment


@router.get("/repositories/{repo_id}/readiness/latest", response_model=ReadinessAssessmentOut)
def get_latest_readiness(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> ReadinessAssessment:
    assessment = db.scalar(
        select(ReadinessAssessment)
        .where(ReadinessAssessment.repository_id == repo_id)
        .order_by(ReadinessAssessment.id.desc())
        .limit(1)
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No readiness assessment found for this repository",
        )
    return assessment


@router.get("/repositories/{repo_id}/security-findings", response_model=list[SecurityFindingOut])
def list_security_findings(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[SecurityFinding]:
    return list(
        db.scalars(
            select(SecurityFinding)
            .where(SecurityFinding.repository_id == repo_id)
            .order_by(SecurityFinding.id.desc())
        )
    )
