"""Always-on background reconciliation worker (runs even when UI is closed)."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import TokenVault
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.repository import ReadinessAssessment, Repository
from app.modules.analytics.service import compute_repository_analytics
from app.modules.governance.checkpoints import enforce_org_checkpoints_for_repo
from app.modules.intelligence.scanner import run_repository_scan
from app.modules.notifications.service import create_notification
from app.modules.readiness.auditor import evaluate_readiness
from app.modules.registry.service import resolve_github_token, sync_repository

logger = logging.getLogger(__name__)


@dataclass
class SchedulerState:
    enabled: bool = True
    running: bool = False
    interval_seconds: int = 900
    runs_count: int = 0
    last_run_at: str | None = None
    last_summary: dict[str, Any] = field(default_factory=dict)
    last_error: str | None = None


scheduler_state = SchedulerState()


async def run_reconciliation_cycle(
    db: Session,
    settings: Settings,
    vault: TokenVault,
) -> dict[str, Any]:
    """Sync all active repositories, detect readiness regressions, and enforce checkpoints."""
    repos = list(db.scalars(select(Repository).where(Repository.is_deleted.is_(False))))
    synced = 0
    regressions = 0
    errors = 0

    for repo in repos:
        try:
            prev_assessment = db.scalar(
                select(ReadinessAssessment)
                .where(ReadinessAssessment.repository_id == repo.id)
                .order_by(ReadinessAssessment.id.desc())
                .limit(1)
            )
            prev_score = prev_assessment.overall_score if prev_assessment else None

            token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
            client = GitHubClient(token=token, base_url=settings.github_api_url)
            try:
                await sync_repository(db, repo, client=client, actor="scheduler-daemon")
            except GitHubAPIError as exc:
                logger.warning("Scheduler sync warning for %s: %s", repo.full_name, exc)

            scan = await run_repository_scan(db, repo, client=client)
            assessment = evaluate_readiness(db, repo, scan)

            if prev_score is not None and (prev_score - assessment.overall_score) >= 5.0:
                regressions += 1
                await create_notification(
                    db,
                    dedup_key=f"readiness_regression:{repo.id}:{assessment.id}",
                    event_type="readiness_regression",
                    severity="high",
                    title=f"Readiness regression on {repo.full_name}",
                    context=f"Score dropped from {prev_score} to {assessment.overall_score}/100.",
                    recommended_action="Inspect recent commits and missing governance artifacts.",
                    repository_id=repo.id,
                    github_url=repo.html_url,
                    settings=settings,
                )

            await enforce_org_checkpoints_for_repo(db, repo, settings=settings, actor="scheduler-daemon")
            compute_repository_analytics(db, repo, save_snapshot=True)
            synced += 1
        except Exception as exc:  # noqa: BLE001
            errors += 1
            logger.exception("Scheduler error on %s: %s", repo.full_name, exc)

    summary = {
        "repositories_processed": synced,
        "regressions_detected": regressions,
        "errors": errors,
        "completed_at": utcnow().isoformat(),
    }
    scheduler_state.runs_count += 1
    scheduler_state.last_run_at = summary["completed_at"]
    scheduler_state.last_summary = summary
    scheduler_state.last_error = None if errors == 0 else f"{errors} repository error(s)"
    return summary


async def scheduler_loop(settings: Settings) -> None:
    """Periodic background loop running inside FastAPI lifespan."""
    scheduler_state.enabled = settings.scheduler_enabled
    scheduler_state.interval_seconds = settings.scheduler_interval_seconds
    scheduler_state.running = True
    vault = TokenVault(settings.encryption_key)
    try:
        while True:
            await asyncio.sleep(max(30, settings.scheduler_interval_seconds))
            db = SessionLocal()
            try:
                await run_reconciliation_cycle(db, settings, vault)
            except Exception as exc:  # noqa: BLE001
                scheduler_state.last_error = str(exc)
                logger.exception("Background scheduler cycle failed: %s", exc)
            finally:
                db.close()
    except asyncio.CancelledError:
        scheduler_state.running = False
        raise
