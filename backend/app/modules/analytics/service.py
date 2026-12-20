"""Evidence-backed Analytics Engine computing metrics from persisted repository data."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.contribution import CIRun, CommitRecord, Contributor, Issue, PullRequest
from app.models.operations import AnalyticsSnapshot, Notification
from app.models.repository import ReadinessAssessment, Repository, RepositoryScan, SecurityFinding


def compute_repository_analytics(
    db: Session, repo: Repository, *, save_snapshot: bool = False
) -> dict[str, Any]:
    """Compute explainable engineering & health metrics from real DB records."""
    commits = list(db.scalars(select(CommitRecord).where(CommitRecord.repository_id == repo.id)))
    prs = list(db.scalars(select(PullRequest).where(PullRequest.repository_id == repo.id)))
    issues = list(db.scalars(select(Issue).where(Issue.repository_id == repo.id)))
    ci_runs = list(db.scalars(select(CIRun).where(CIRun.repository_id == repo.id)))
    sec_open = (
        db.scalar(
            select(func.count(SecurityFinding.id)).where(
                SecurityFinding.repository_id == repo.id, SecurityFinding.status == "open"
            )
        )
        or 0
    )

    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    latest_readiness = db.scalar(
        select(ReadinessAssessment)
        .where(ReadinessAssessment.repository_id == repo.id)
        .order_by(ReadinessAssessment.id.desc())
        .limit(1)
    )

    merged_prs = sum(1 for p in prs if p.merged)
    closed_unmerged = sum(1 for p in prs if p.state == "closed" and not p.merged)
    open_prs = sum(1 for p in prs if p.state == "open")
    pr_merge_rate = round((merged_prs / len(prs)) * 100.0, 1) if prs else 0.0

    open_issues = [i for i in issues if i.state == "open"]
    stale_issues = sum(1 for i in open_issues if i.is_stale)
    conv_commits = sum(1 for c in commits if c.is_conventional)
    conv_rate = round((conv_commits / len(commits)) * 100.0, 1) if commits else 0.0

    completed_ci = [r for r in ci_runs if r.conclusion is not None]
    ci_success = sum(1 for r in completed_ci if r.conclusion == "success")
    ci_failure = sum(1 for r in completed_ci if r.conclusion in ("failure", "timed_out"))
    ci_success_rate = round((ci_success / len(completed_ci)) * 100.0, 1) if completed_ci else 0.0
    ci_failure_rate = round((ci_failure / len(completed_ci)) * 100.0, 1) if completed_ci else 0.0

    merge_durations_hours: list[float] = []
    for p in prs:
        if p.merged and p.github_created_at and p.merged_at:
            delta_h = (p.merged_at - p.github_created_at).total_seconds() / 3600.0
            if delta_h >= 0:
                merge_durations_hours.append(delta_h)
    avg_merge_hours = (
        round(sum(merge_durations_hours) / len(merge_durations_hours), 1)
        if merge_durations_hours
        else None
    )

    scan_health = latest_scan.health_score if latest_scan else 40.0
    readiness_score = latest_readiness.overall_score if latest_readiness else 40.0
    ci_component = ci_success_rate if completed_ci else 50.0
    security_penalty = min(30.0, sec_open * 10.0)

    project_health = round(
        max(
            0.0,
            min(
                100.0,
                (0.35 * scan_health)
                + (0.35 * readiness_score)
                + (0.30 * ci_component)
                - security_penalty,
            ),
        ),
        1,
    )

    metrics = {
        "repository_id": repo.id,
        "full_name": repo.full_name,
        "computed_at": utcnow().isoformat(),
        "project_health_score": project_health,
        "health_components": {
            "engineering_scan_score": scan_health,
            "contribution_readiness_score": readiness_score,
            "ci_reliability_score": ci_component,
            "open_security_penalty": security_penalty,
        },
        "commits_tracked": len(commits),
        "conventional_commit_rate": conv_rate,
        "prs_total": len(prs),
        "prs_open": open_prs,
        "prs_merged": merged_prs,
        "prs_closed_unmerged": closed_unmerged,
        "pr_merge_rate": pr_merge_rate,
        "issues_total": len(issues),
        "issues_open": len(open_issues),
        "issues_stale": stale_issues,
        "ci_runs_total": len(ci_runs),
        "ci_success_rate": ci_success_rate,
        "ci_failure_rate": ci_failure_rate,
        "avg_merge_hours": avg_merge_hours,
        "open_security_findings": sec_open,
    }

    if save_snapshot:
        db.add(
            AnalyticsSnapshot(
                repository_id=repo.id,
                project_health_score=project_health,
                metrics=metrics,
            )
        )
        db.commit()

    return metrics


def compute_portfolio_overview(db: Session) -> dict[str, Any]:
    """Compute cross-repository overview KPIs for the Maintainer Command Center."""
    repos = list(db.scalars(select(Repository).where(Repository.is_deleted.is_(False))))
    repo_summaries = [compute_repository_analytics(db, r) for r in repos]

    avg_health = (
        round(sum(r["project_health_score"] for r in repo_summaries) / len(repo_summaries), 1)
        if repo_summaries
        else 0.0
    )
    avg_readiness = (
        round(
            sum(r["health_components"]["contribution_readiness_score"] for r in repo_summaries)
            / len(repo_summaries),
            1,
        )
        if repo_summaries
        else 0.0
    )
    open_issues_total = sum(r["issues_open"] for r in repo_summaries)
    open_prs_total = sum(r["prs_open"] for r in repo_summaries)
    unread_alerts = (
        db.scalar(select(func.count(Notification.id)).where(Notification.is_read.is_(False))) or 0
    )
    active_contributors = db.scalar(select(func.count(Contributor.id))) or 0

    return {
        "repositories_count": len(repos),
        "average_health_score": avg_health,
        "average_readiness_score": avg_readiness,
        "open_issues_total": open_issues_total,
        "pending_prs_total": open_prs_total,
        "unread_alerts_count": unread_alerts,
        "contributors_count": active_contributors,
        "repositories": repo_summaries,
    }
