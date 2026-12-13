"""Repository Registry & GitHub incremental synchronization service."""

import logging
import re
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import ActionLevel, TokenVault
from app.db.base import utcnow
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.contribution import CIRun, CommitRecord, Contributor, Issue, PullRequest
from app.models.identity import AuditEvent, GitHubConnection
from app.models.repository import Organization, Repository, RepositorySettings
from app.schemas.common import GitHubConnectionCreate, RepositoryRegister, SyncResultOut

logger = logging.getLogger(__name__)

CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-zA-Z0-9_.\-/]+\))?!?:\s+.+"
)
ISSUE_REF_RE = re.compile(r"#(\d+)")


def _parse_gh_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def record_audit_event(
    db: Session,
    *,
    actor: str,
    action_level: ActionLevel | str,
    action_name: str,
    target_type: str,
    target_id: str,
    approved: bool = True,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor=actor,
        action_level=str(action_level),
        action_name=action_name,
        target_type=target_type,
        target_id=target_id,
        approved=approved,
        details=details or {},
    )
    db.add(event)
    return event


def create_github_connection(
    db: Session,
    payload: GitHubConnectionCreate,
    vault: TokenVault,
    actor: str = "local-maintainer",
) -> GitHubConnection:
    conn = GitHubConnection(
        account_login=payload.account_login,
        account_type=payload.account_type,
        auth_mode=payload.auth_mode,
        encrypted_token=vault.encrypt(payload.token),
        scopes=payload.scopes,
        permission_level=payload.permission_level,
        is_active=True,
        last_verified_at=utcnow(),
    )
    db.add(conn)
    db.flush()
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="github_connection.create",
        target_type="github_connection",
        target_id=str(conn.id),
        approved=True,
        details={"account_login": conn.account_login, "permission_level": conn.permission_level},
    )
    db.commit()
    db.refresh(conn)
    return conn


def resolve_github_token(
    db: Session,
    settings: Settings,
    vault: TokenVault,
    connection_id: int | None = None,
) -> str | None:
    if connection_id is not None:
        conn = db.get(GitHubConnection, connection_id)
        if conn and conn.is_active:
            return vault.decrypt(conn.encrypted_token)
    stmt = (
        select(GitHubConnection)
        .where(GitHubConnection.is_active.is_(True))
        .order_by(GitHubConnection.id.desc())
        .limit(1)
    )
    conn = db.scalar(stmt)
    if conn:
        return vault.decrypt(conn.encrypted_token)
    if settings.github_token:
        return settings.github_token
    return None


def _upsert_contributor(
    db: Session,
    login: str | None,
    github_user_id: int | None = None,
    avatar_url: str | None = None,
) -> Contributor | None:
    if not login:
        return None
    contrib = db.scalar(select(Contributor).where(Contributor.login == login))
    if not contrib:
        contrib = Contributor(
            login=login,
            github_user_id=github_user_id,
            avatar_url=avatar_url,
            last_active_at=utcnow(),
        )
        db.add(contrib)
        db.flush()
    else:
        if github_user_id and not contrib.github_user_id:
            contrib.github_user_id = github_user_id
        if avatar_url and not contrib.avatar_url:
            contrib.avatar_url = avatar_url
        contrib.last_active_at = utcnow()
    return contrib


async def register_repository(
    db: Session,
    payload: RepositoryRegister,
    *,
    client: GitHubClient,
    actor: str = "local-maintainer",
) -> Repository:
    full_name = f"{payload.owner}/{payload.name}"
    existing = db.scalar(select(Repository).where(Repository.full_name == full_name))
    if existing:
        if existing.is_deleted:
            existing.is_deleted = False
        if payload.local_path:
            existing.local_path = payload.local_path
        existing.category = payload.category
        existing.project_group = payload.project_group
        db.commit()
        db.refresh(existing)
        return existing

    org = db.scalar(select(Organization).where(Organization.login == payload.owner))
    if not org:
        org = Organization(login=payload.owner, name=payload.owner)
        db.add(org)
        db.flush()

    repo = Repository(
        organization_id=org.id,
        connection_id=payload.connection_id,
        owner=payload.owner,
        name=payload.name,
        full_name=full_name,
        html_url=f"https://github.com/{full_name}",
        local_path=payload.local_path,
        category=payload.category,
        project_group=payload.project_group,
    )
    db.add(repo)
    db.flush()
    db.add(RepositorySettings(repository_id=repo.id))
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.OBSERVE,
        action_name="repository.register",
        target_type="repository",
        target_id=full_name,
        approved=True,
        details={"local_path": payload.local_path, "category": payload.category},
    )
    db.commit()
    db.refresh(repo)

    if payload.sync_immediately:
        try:
            await sync_repository(db, repo, client=client, actor=actor)
        except GitHubAPIError as exc:
            logger.warning("Initial sync skipped/failed for %s: %s", full_name, exc)
    return repo


async def sync_repository(
    db: Session,
    repo: Repository,
    *,
    client: GitHubClient,
    actor: str = "local-maintainer",
) -> SyncResultOut:
    """Synchronize repository metadata, issues, PRs, commits, and CI runs from GitHub."""
    repo_resp = await client.get_repository(repo.owner, repo.name, etag=repo.last_etag)
    if not repo_resp.not_modified and isinstance(repo_resp.data, dict):
        data = repo_resp.data
        repo.github_repo_id = data.get("id")
        repo.html_url = data.get("html_url", repo.html_url)
        repo.description = data.get("description")
        repo.primary_language = data.get("language")
        repo.default_branch = data.get("default_branch", repo.default_branch)
        repo.is_private = bool(data.get("private", False))
        repo.is_archived = bool(data.get("archived", False))
        repo.topics = data.get("topics") or []
        repo.stars_count = int(data.get("stargazers_count", 0))
        repo.forks_count = int(data.get("forks_count", 0))
        repo.open_issues_count = int(data.get("open_issues_count", 0))
        license_info = data.get("license") or {}
        repo.license_spdx = license_info.get("spdx_id")
        if repo_resp.etag:
            repo.last_etag = repo_resp.etag

    issues_synced = 0
    for item in await client.list_issues(repo.owner, repo.name, state="all", per_page=30):
        user = item.get("user") or {}
        _upsert_contributor(db, user.get("login"), user.get("id"), user.get("avatar_url"))
        number = int(item["number"])
        issue = db.scalar(
            select(Issue).where(Issue.repository_id == repo.id, Issue.number == number)
        )
        labels = [
            lbl.get("name", "") for lbl in (item.get("labels") or []) if isinstance(lbl, dict)
        ]
        if not issue:
            issue = Issue(
                repository_id=repo.id,
                github_issue_id=item.get("id"),
                number=number,
                title=item.get("title", ""),
                body=item.get("body") or "",
                state=item.get("state", "open"),
                author_login=user.get("login"),
                labels=labels,
                html_url=item.get("html_url", f"{repo.html_url}/issues/{number}"),
                github_created_at=_parse_gh_dt(item.get("created_at")),
                github_updated_at=_parse_gh_dt(item.get("updated_at")),
            )
            db.add(issue)
        else:
            issue.title = item.get("title", issue.title)
            issue.body = item.get("body") or ""
            issue.state = item.get("state", issue.state)
            issue.labels = labels
            issue.github_updated_at = _parse_gh_dt(item.get("updated_at"))
        issues_synced += 1

    prs_synced = 0
    for item in await client.list_pull_requests(repo.owner, repo.name, state="all", per_page=30):
        user = item.get("user") or {}
        contrib = _upsert_contributor(db, user.get("login"), user.get("id"), user.get("avatar_url"))
        number = int(item["number"])
        pr = db.scalar(
            select(PullRequest).where(
                PullRequest.repository_id == repo.id, PullRequest.number == number
            )
        )
        body = item.get("body") or ""
        linked_issues = [int(m) for m in ISSUE_REF_RE.findall(body)]
        merged_at = _parse_gh_dt(item.get("merged_at"))
        is_merged = merged_at is not None
        if not pr:
            pr = PullRequest(
                repository_id=repo.id,
                github_pr_id=item.get("id"),
                number=number,
                title=item.get("title", ""),
                body=body,
                state=item.get("state", "open"),
                is_draft=bool(item.get("draft", False)),
                merged=is_merged,
                author_login=user.get("login"),
                head_branch=(item.get("head") or {}).get("ref", ""),
                base_branch=(item.get("base") or {}).get("ref", repo.default_branch),
                html_url=item.get("html_url", f"{repo.html_url}/pull/{number}"),
                linked_issue_numbers=linked_issues,
                github_created_at=_parse_gh_dt(item.get("created_at")),
                github_updated_at=_parse_gh_dt(item.get("updated_at")),
                merged_at=merged_at,
            )
            db.add(pr)
            if contrib:
                contrib.prs_submitted += 1
                if is_merged:
                    contrib.prs_merged += 1
        else:
            pr.title = item.get("title", pr.title)
            pr.body = body
            pr.state = item.get("state", pr.state)
            pr.is_draft = bool(item.get("draft", False))
            pr.merged = is_merged
            pr.linked_issue_numbers = linked_issues
            pr.github_updated_at = _parse_gh_dt(item.get("updated_at"))
            pr.merged_at = merged_at
        prs_synced += 1

    commits_synced = 0
    try:
        commits = await client.list_commits(repo.owner, repo.name, per_page=20)
    except GitHubAPIError:
        commits = []
    for item in commits:
        sha = item.get("sha")
        if not sha:
            continue
        existing_commit = db.scalar(
            select(CommitRecord).where(
                CommitRecord.repository_id == repo.id, CommitRecord.sha == sha
            )
        )
        if existing_commit:
            continue
        commit_obj = item.get("commit") or {}
        message = commit_obj.get("message", "")
        author_obj = item.get("author") or {}
        author_login = author_obj.get("login")
        first_line = message.splitlines()[0] if message else ""
        db.add(
            CommitRecord(
                repository_id=repo.id,
                sha=sha,
                author_login=author_login,
                message=message,
                is_conventional=bool(CONVENTIONAL_COMMIT_RE.match(first_line)),
                committed_at=_parse_gh_dt((commit_obj.get("author") or {}).get("date")),
            )
        )
        commits_synced += 1

    ci_runs_synced = 0
    try:
        runs = await client.list_workflow_runs(repo.owner, repo.name, per_page=15)
    except GitHubAPIError:
        runs = []
    for item in runs:
        gh_run_id = item.get("id")
        if not gh_run_id:
            continue
        existing_run = db.scalar(select(CIRun).where(CIRun.github_run_id == gh_run_id))
        if not existing_run:
            db.add(
                CIRun(
                    repository_id=repo.id,
                    github_run_id=gh_run_id,
                    workflow_name=item.get("name", "CI"),
                    branch=item.get("head_branch", repo.default_branch),
                    status=item.get("status", "completed"),
                    conclusion=item.get("conclusion"),
                    html_url=item.get("html_url"),
                )
            )
        else:
            existing_run.status = item.get("status", existing_run.status)
            existing_run.conclusion = item.get("conclusion", existing_run.conclusion)
        ci_runs_synced += 1

    repo.last_synced_at = utcnow()
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.OBSERVE,
        action_name="repository.sync",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
        details={
            "issues_synced": issues_synced,
            "prs_synced": prs_synced,
            "commits_synced": commits_synced,
            "ci_runs_synced": ci_runs_synced,
        },
    )
    db.commit()
    db.refresh(repo)
    return SyncResultOut(
        repository_id=repo.id,
        full_name=repo.full_name,
        issues_synced=issues_synced,
        prs_synced=prs_synced,
        commits_synced=commits_synced,
        ci_runs_synced=ci_runs_synced,
        not_modified=repo_resp.not_modified,
    )
