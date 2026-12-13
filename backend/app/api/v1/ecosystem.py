"""Documented Ecosystem APIs for gsoc-navigator-os & opensource-pulse integration."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_actor
from app.db.session import get_db
from app.integrations.ecosystem_client import PulseClient
from app.models.contribution import Issue
from app.models.repository import ReadinessAssessment, Repository
from app.modules.analytics.service import compute_portfolio_overview

router = APIRouter(prefix="/ecosystem", tags=["ecosystem"])


@router.get("/readiness")
def ecosystem_readiness(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    """Expose repository contribution readiness for gsoc-navigator-os."""
    repos = list(db.scalars(select(Repository).where(Repository.is_deleted.is_(False))))
    results: list[dict[str, Any]] = []
    for repo in repos:
        latest = db.scalar(
            select(ReadinessAssessment)
            .where(ReadinessAssessment.repository_id == repo.id)
            .order_by(ReadinessAssessment.id.desc())
            .limit(1)
        )
        results.append(
            {
                "repository": repo.full_name,
                "html_url": repo.html_url,
                "primary_language": repo.primary_language,
                "readiness_score": latest.overall_score if latest else None,
                "readiness_tier": latest.readiness_tier if latest else "unassessed",
                "critical_blockers": latest.critical_blockers if latest else [],
            }
        )
    return results


@router.get("/issues")
def ecosystem_issues(
    difficulty: str | None = Query(default=None),
    good_first_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    """Expose classified open issues for gsoc-navigator-os contributor matching."""
    stmt = select(Issue).where(Issue.state == "open")
    if difficulty:
        stmt = stmt.where(Issue.difficulty == difficulty)
    if good_first_only:
        stmt = stmt.where(Issue.is_good_first_issue.is_(True))
    issues = list(db.scalars(stmt.order_by(Issue.id.desc()).limit(50)))
    return [
        {
            "repository_id": i.repository_id,
            "number": i.number,
            "title": i.title,
            "html_url": i.html_url,
            "category": i.category,
            "difficulty": i.difficulty,
            "required_skills": i.required_skills,
            "quality_score": i.quality_score,
            "is_good_first_issue": i.is_good_first_issue,
        }
        for i in issues
    ]


@router.get("/health")
def ecosystem_health(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Expose portfolio health summary for downstream OSS ecosystem consumers."""
    return compute_portfolio_overview(db)


@router.get("/pulse-signals")
async def get_pulse_signals(
    limit: int = Query(default=10, ge=1, le=50),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Fetch external community signals from opensource-pulse without duplicating its logic."""
    client = PulseClient(settings.pulse_base_url, settings.pulse_api_key)
    return await client.fetch_recent_signals(limit=limit)
