"""Analytics, Notifications, and GitHub Webhook API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    TokenVault,
    get_current_actor,
    get_token_vault,
    verify_github_signature,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.models.contribution import Contributor
from app.models.operations import AnalyticsSnapshot, Notification
from app.models.repository import Repository
from app.modules.analytics.service import compute_portfolio_overview, compute_repository_analytics
from app.modules.notifications.service import process_github_webhook
from app.modules.scheduler.worker import run_reconciliation_cycle, scheduler_state

router = APIRouter(tags=["analytics_notifications"])


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int | None
    event_type: str
    severity: str
    title: str
    context: str
    recommended_action: str
    contributor_login: str | None
    github_url: str | None
    channels_dispatched: list[str]
    is_read: bool
    created_at: datetime


@router.get("/analytics/overview")
def get_analytics_overview(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    return compute_portfolio_overview(db)


@router.get("/analytics/repositories/{repo_id}")
def get_repository_analytics(
    repo_id: int,
    save_snapshot: bool = Query(default=False),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return compute_repository_analytics(db, repo, save_snapshot=save_snapshot)


@router.get("/analytics/repositories/{repo_id}/history")
def get_repository_history(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    snaps = db.scalars(
        select(AnalyticsSnapshot)
        .where(AnalyticsSnapshot.repository_id == repo_id)
        .order_by(AnalyticsSnapshot.captured_at.desc())
        .limit(30)
    )
    return [
        {
            "id": s.id,
            "project_health_score": s.project_health_score,
            "captured_at": s.captured_at.isoformat(),
            "metrics": s.metrics,
        }
        for s in snaps
    ]


@router.get("/analytics/contributors")
def get_contributor_analytics(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    contribs = db.scalars(select(Contributor).order_by(Contributor.prs_merged.desc()))
    return [
        {
            "login": c.login,
            "experience_level": c.experience_level,
            "prs_submitted": c.prs_submitted,
            "prs_merged": c.prs_merged,
            "merge_ratio": round((c.prs_merged / c.prs_submitted) * 100.0, 1)
            if c.prs_submitted
            else 0.0,
            "reviews_participated": c.reviews_participated,
            "issues_resolved": c.issues_resolved,
            "onboarding_status": c.onboarding_status,
        }
        for c in contribs
    ]


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[Notification]:
    stmt = select(Notification)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    if severity:
        stmt = stmt.where(Notification.severity == severity)
    return list(db.scalars(stmt.order_by(Notification.id.desc()).limit(100)))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> Notification:
    notif = db.get(Notification, notification_id)
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    notif.read_at = utcnow()
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/webhooks/github")
async def receive_github_webhook(
    request: Request,
    x_github_event: str = Header(default="ping"),
    x_github_delivery: str = Header(default=""),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    raw_body = await request.body()
    if settings.github_webhook_secret:
        if not verify_github_signature(
            raw_body, x_hub_signature_256, settings.github_webhook_secret
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature"
            )
    if not x_github_delivery:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Missing X-GitHub-Delivery header"
        )
    payload = await request.json()
    return await process_github_webhook(
        db,
        delivery_id=x_github_delivery,
        event_name=x_github_event,
        payload=payload,
        settings=settings,
    )


@router.get("/scheduler/status")
def get_scheduler_status(_actor: str = Depends(get_current_actor)) -> dict[str, Any]:
    """Return always-on background reconciliation daemon status."""
    return {
        "enabled": scheduler_state.enabled,
        "running": scheduler_state.running,
        "interval_seconds": scheduler_state.interval_seconds,
        "runs_count": scheduler_state.runs_count,
        "last_run_at": scheduler_state.last_run_at,
        "last_summary": scheduler_state.last_summary,
        "last_error": scheduler_state.last_error,
    }


@router.post("/scheduler/run-now")
async def trigger_scheduler_now(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Manually trigger one full background reconciliation cycle."""
    return await run_reconciliation_cycle(db, settings, vault)
