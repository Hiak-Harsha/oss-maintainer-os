"""Governance Policy Engine API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import ActionLevel, TokenVault, get_current_actor, get_token_vault
from app.db.session import get_db
from app.integrations.github_bot import apply_governance_pr, protect_default_branch
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.governance import GovernancePolicy, PolicyVersion
from app.models.repository import Repository
from app.modules.governance.checkpoints import (
    enforce_org_checkpoints_for_repo,
    evaluate_org_checkpoints,
)
from app.modules.governance.service import (
    create_policy,
    evaluate_compliance,
    generate_governance_previews,
    update_policy,
)
from app.modules.registry.service import record_audit_event, resolve_github_token

router = APIRouter(tags=["governance"])


class PolicyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    scope: str = Field(default="repository", pattern="^(organization|repository|directory)$")
    repository_id: int | None = None
    organization_id: int | None = None
    directory_path: str | None = None
    rules: dict[str, Any] = Field(default_factory=dict)


class PolicyUpdate(BaseModel):
    rules: dict[str, Any]
    change_summary: str = Field(min_length=3, max_length=300)


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    scope: str
    organization_id: int | None
    repository_id: int | None
    directory_path: str | None
    is_active: bool
    current_version: int
    rules: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class PolicyVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_id: int
    version_number: int
    rules_snapshot: dict[str, Any]
    change_summary: str
    created_by: str
    created_at: datetime


class PreviewRequest(BaseModel):
    files: list[str] | None = None


class ApplyPRRequest(BaseModel):
    approved: bool = False
    files: list[str] | None = None
    branch_name: str = "chore/ossm-governance-pack"


class ProtectBranchRequest(BaseModel):
    approved: bool = False
    required_approvals: int = Field(default=1, ge=1, le=6)
    enforce_admins: bool = False


@router.post("/policies", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
def create_governance_policy(
    payload: PolicyCreate,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> GovernancePolicy:
    return create_policy(
        db,
        name=payload.name,
        scope=payload.scope,
        rules=payload.rules,
        repository_id=payload.repository_id,
        organization_id=payload.organization_id,
        directory_path=payload.directory_path,
        actor=actor,
    )


@router.get("/policies", response_model=list[PolicyOut])
def list_policies(
    repository_id: int | None = None,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[GovernancePolicy]:
    stmt = select(GovernancePolicy).where(GovernancePolicy.is_active.is_(True))
    if repository_id is not None:
        stmt = stmt.where(GovernancePolicy.repository_id == repository_id)
    return list(db.scalars(stmt.order_by(GovernancePolicy.id.desc())))


@router.patch("/policies/{policy_id}", response_model=PolicyOut)
def patch_policy(
    policy_id: int,
    payload: PolicyUpdate,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> GovernancePolicy:
    policy = db.get(GovernancePolicy, policy_id)
    if not policy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found")
    return update_policy(
        db, policy, rules=payload.rules, change_summary=payload.change_summary, actor=actor
    )


@router.get("/policies/{policy_id}/versions", response_model=list[PolicyVersionOut])
def list_policy_versions(
    policy_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[PolicyVersion]:
    return list(
        db.scalars(
            select(PolicyVersion)
            .where(PolicyVersion.policy_id == policy_id)
            .order_by(PolicyVersion.version_number.desc())
        )
    )


@router.get("/repositories/{repo_id}/compliance")
def get_repository_compliance(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return evaluate_compliance(db, repo)


@router.post("/repositories/{repo_id}/governance/preview")
def preview_governance_files(
    repo_id: int,
    payload: PreviewRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    previews = generate_governance_previews(db, repo, files=payload.files)
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.PREPARE,
        action_name="governance.preview",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
        details={"file_count": len(previews)},
    )
    db.commit()
    return {"repository_id": repo.id, "full_name": repo.full_name, "previews": previews}


@router.post("/repositories/{repo_id}/governance/apply-pr")
async def apply_governance_as_pr(
    repo_id: int,
    payload: ApplyPRRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Open an approved draft Pull Request on GitHub with missing governance files."""
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub token required for bot PR apply")
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    try:
        return await apply_governance_pr(
            db,
            repo,
            client=client,
            approved=payload.approved,
            files=payload.files,
            branch_name=payload.branch_name,
            actor=actor,
        )
    except GitHubAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/repositories/{repo_id}/governance/protect-branch")
async def protect_repository_branch(
    repo_id: int,
    payload: ProtectBranchRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Enable approved branch protection on the repository default branch."""
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub token required")
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    try:
        return await protect_default_branch(
            db,
            repo,
            client=client,
            approved=payload.approved,
            required_approvals=payload.required_approvals,
            enforce_admins=payload.enforce_admins,
            actor=actor,
        )
    except GitHubAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/repositories/{repo_id}/checkpoints")
def get_repository_checkpoints(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return evaluate_org_checkpoints(db, repo)


@router.post("/repositories/{repo_id}/checkpoints/enforce")
async def enforce_repository_checkpoints(
    repo_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return await enforce_org_checkpoints_for_repo(db, repo, settings=settings, actor=actor)


@router.post("/organizations/enforce-checkpoints")
async def enforce_all_org_checkpoints(
    contributions_only: bool = False,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Run org-wide checkpoint enforcement across all connected repositories."""
    repos = list(db.scalars(select(Repository).where(Repository.is_deleted.is_(False))))
    reports: list[dict[str, Any]] = []
    for repo in repos:
        report = await enforce_org_checkpoints_for_repo(db, repo, settings=settings, actor=actor)
        if contributions_only and not report["has_active_contributions"]:
            continue
        reports.append(report)
    compliant = sum(1 for r in reports if r["org_compliant"])
    return {
        "total_evaluated": len(reports),
        "org_compliant_count": compliant,
        "non_compliant_count": len(reports) - compliant,
        "reports": reports,
    }
