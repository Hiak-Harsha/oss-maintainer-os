"""Persistent Notification Engine with deduplication, prioritization, and optional webhooks."""

import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.contribution import Issue, PullRequest
from app.models.operations import Notification, WebhookDelivery
from app.models.repository import Repository
from app.modules.issues.service import audit_and_classify_issue
from app.modules.pull_requests.service import analyze_pull_request

logger = logging.getLogger(__name__)


async def create_notification(
    db: Session,
    *,
    dedup_key: str,
    event_type: str,
    severity: str,
    title: str,
    context: str,
    recommended_action: str = "",
    repository_id: int | None = None,
    contributor_login: str | None = None,
    github_url: str | None = None,
    settings: Settings | None = None,
) -> Notification:
    """Create a deduplicated persistent notification and optionally dispatch to external channels."""
    existing = db.scalar(select(Notification).where(Notification.dedup_key == dedup_key))
    if existing:
        return existing

    channels = ["in_app"]
    if settings and severity in ("critical", "high"):
        if settings.discord_webhook_url:
            if await _post_discord(settings.discord_webhook_url, title, context, severity):
                channels.append("discord")
        if settings.telegram_bot_token and settings.telegram_chat_id:
            if await _post_telegram(
                settings.telegram_bot_token,
                settings.telegram_chat_id,
                f"[{severity.upper()}] {title}\n{context}",
            ):
                channels.append("telegram")

    notif = Notification(
        repository_id=repository_id,
        dedup_key=dedup_key,
        event_type=event_type,
        severity=severity,
        title=title,
        context=context,
        recommended_action=recommended_action,
        contributor_login=contributor_login,
        github_url=github_url,
        channels_dispatched=channels,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


async def _post_discord(webhook_url: str, title: str, context: str, severity: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                webhook_url,
                json={"content": f"**[{severity.upper()}] {title}**\n{context}"},
            )
            return resp.status_code < 300
    except httpx.RequestError:
        logger.warning("Discord notification delivery failed")
        return False


async def _post_telegram(bot_token: str, chat_id: str, text: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": text},
            )
            return resp.status_code < 300
    except httpx.RequestError:
        logger.warning("Telegram notification delivery failed")
        return False


async def process_github_webhook(
    db: Session,
    *,
    delivery_id: str,
    event_name: str,
    payload: dict[str, Any],
    settings: Settings,
) -> dict[str, Any]:
    """Idempotently process a GitHub webhook event with replay protection."""
    existing_delivery = db.scalar(
        select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id)
    )
    if existing_delivery:
        return {"status": "duplicate_ignored", "delivery_id": delivery_id}

    repo_full_name = (payload.get("repository") or {}).get("full_name")
    repo = (
        db.scalar(select(Repository).where(Repository.full_name == repo_full_name))
        if repo_full_name
        else None
    )

    db.add(
        WebhookDelivery(
            delivery_id=delivery_id,
            event_name=event_name,
            repository_full_name=repo_full_name,
        )
    )
    db.flush()

    action = payload.get("action", "")
    notification_created = False

    if event_name == "pull_request" and action in ("opened", "synchronize", "reopened"):
        pr = payload.get("pull_request") or {}
        number = pr.get("number")
        auto_analyzed = False
        if repo and number is not None:
            pr_row = db.scalar(
                select(PullRequest).where(
                    PullRequest.repository_id == repo.id,
                    PullRequest.number == int(number),
                )
            )
            if not pr_row:
                pr_row = PullRequest(
                    repository_id=repo.id,
                    github_pr_id=pr.get("id"),
                    number=int(number),
                    title=pr.get("title", ""),
                    body=pr.get("body") or "",
                    state=pr.get("state", "open"),
                    is_draft=bool(pr.get("draft", False)),
                    author_login=(pr.get("user") or {}).get("login"),
                    head_branch=(pr.get("head") or {}).get("ref", ""),
                    base_branch=(pr.get("base") or {}).get("ref", repo.default_branch),
                    html_url=pr.get("html_url", f"{repo.html_url}/pull/{number}"),
                )
                db.add(pr_row)
                db.flush()
            else:
                pr_row.title = pr.get("title", pr_row.title)
                pr_row.body = pr.get("body") or pr_row.body
                pr_row.state = pr.get("state", pr_row.state)
            await analyze_pull_request(db, repo, pr_row, client=None)
            auto_analyzed = True
        await create_notification(
            db,
            dedup_key=f"pr:{repo_full_name}:{number}:{action}:{delivery_id}",
            event_type="pr_requires_review",
            severity="medium",
            title=f"PR #{number} {action} on {repo_full_name}",
            context=f"{pr.get('title', 'Pull request updated')}"
            + (" (auto-analyzed)" if auto_analyzed else ""),
            recommended_action="Run PR Intelligence analysis and review changes.",
            repository_id=repo.id if repo else None,
            contributor_login=(pr.get("user") or {}).get("login"),
            github_url=pr.get("html_url"),
            settings=settings,
        )
        notification_created = True
    elif event_name == "issues" and action == "opened":
        issue = payload.get("issue") or {}
        number = issue.get("number")
        title = issue.get("title", "")
        is_sec = "security" in title.lower() or "critical" in title.lower()
        if repo and number is not None:
            issue_row = db.scalar(
                select(Issue).where(
                    Issue.repository_id == repo.id,
                    Issue.number == int(number),
                )
            )
            if not issue_row:
                issue_row = Issue(
                    repository_id=repo.id,
                    github_issue_id=issue.get("id"),
                    number=int(number),
                    title=title,
                    body=issue.get("body") or "",
                    state="open",
                    author_login=(issue.get("user") or {}).get("login"),
                    labels=[
                        lbl.get("name", "")
                        for lbl in (issue.get("labels") or [])
                        if isinstance(lbl, dict)
                    ],
                    html_url=issue.get("html_url", f"{repo.html_url}/issues/{number}"),
                )
                db.add(issue_row)
                db.flush()
            audit_and_classify_issue(issue_row, repo)
            is_sec = is_sec or issue_row.category == "security" or issue_row.severity == "critical"
            db.commit()
        await create_notification(
            db,
            dedup_key=f"issue:{repo_full_name}:{number}:opened",
            event_type="new_critical_issue" if is_sec else "new_issue",
            severity="critical" if is_sec else "info",
            title=f"Issue #{number} opened on {repo_full_name}",
            context=title,
            recommended_action="Classify issue and verify reproduction details.",
            repository_id=repo.id if repo else None,
            contributor_login=(issue.get("user") or {}).get("login"),
            github_url=issue.get("html_url"),
            settings=settings,
        )
        notification_created = True
    elif (
        event_name == "workflow_run"
        and (payload.get("workflow_run") or {}).get("conclusion") == "failure"
    ):
        run = payload.get("workflow_run") or {}
        await create_notification(
            db,
            dedup_key=f"ci_fail:{repo_full_name}:{run.get('id')}",
            event_type="ci_failure",
            severity="high",
            title=f"CI failed on {repo_full_name} ({run.get('name', 'workflow')})",
            context=f"Branch {run.get('head_branch')} failed.",
            recommended_action="Inspect CI logs and block merge until passing.",
            repository_id=repo.id if repo else None,
            github_url=run.get("html_url"),
            settings=settings,
        )
        notification_created = True
    else:
        db.commit()

    return {
        "status": "processed",
        "delivery_id": delivery_id,
        "event": event_name,
        "notification_created": notification_created,
    }
