"""Approved GitHub Bot operations (EXECUTE tier only, never auto-merges or overwrites)."""

from typing import Any

from sqlalchemy.orm import Session

from app.core.security import ActionLevel, require_action_permission
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.contribution import PullRequest
from app.models.repository import Repository
from app.modules.governance.service import generate_governance_previews
from app.modules.registry.service import record_audit_event


async def apply_governance_pr(
    db: Session,
    repo: Repository,
    *,
    client: GitHubClient,
    approved: bool,
    files: list[str] | None = None,
    branch_name: str = "chore/ossm-governance-pack",
    actor: str = "local-maintainer",
) -> dict[str, Any]:
    """Create a draft Pull Request with missing governance files after explicit approval."""
    require_action_permission(ActionLevel.EXECUTE, approved=approved)

    previews = generate_governance_previews(db, repo, files=files)
    to_create = [p for p in previews if p["action"] == "create"]
    if not to_create:
        return {"status": "no_missing_files", "pr_url": None, "files_committed": []}

    base_sha = await client.get_branch_sha(repo.owner, repo.name, repo.default_branch)
    try:
        await client.create_branch(repo.owner, repo.name, branch_name, base_sha)
    except GitHubAPIError as exc:
        if exc.status_code != 422:  # 422 = branch already exists
            raise

    committed: list[str] = []
    for item in to_create:
        existing_remote = await client.get_file_text(repo.owner, repo.name, item["path"])
        if existing_remote is not None:
            continue
        await client.upsert_file(
            repo.owner,
            repo.name,
            item["path"],
            item["content"],
            message=f"docs: add {item['path']} via OSS Maintainer OS",
            branch=branch_name,
        )
        committed.append(item["path"])

    if not committed:
        return {"status": "all_files_already_present_on_remote", "pr_url": None, "files_committed": []}

    pr_body = (
        "## OSS Maintainer OS — Governance Pack\n\n"
        "This draft PR adds missing contribution governance and automation files:\n"
        + "\n".join(f"- `{p}`" for p in committed)
        + "\n\n_Generated via explicit maintainer approval (`EXECUTE` tier)._"
    )
    pr_resp = await client.create_pull_request(
        repo.owner,
        repo.name,
        title="chore: add OSS governance & contribution standards",
        body=pr_body,
        head=branch_name,
        base=repo.default_branch,
        draft=True,
    )

    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="governance.apply_pr",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
        details={"branch": branch_name, "files": committed, "pr_url": pr_resp.get("html_url")},
    )
    db.commit()

    return {
        "status": "draft_pr_created",
        "pr_url": pr_resp.get("html_url"),
        "pr_number": pr_resp.get("number"),
        "files_committed": committed,
    }


async def post_pr_advisory_comment(
    db: Session,
    repo: Repository,
    pr: PullRequest,
    *,
    client: GitHubClient,
    approved: bool,
    comment_body: str | None = None,
    actor: str = "local-maintainer",
) -> dict[str, Any]:
    """Post an advisory review summary comment to a GitHub PR after explicit approval."""
    require_action_permission(ActionLevel.EXECUTE, approved=approved)

    body = comment_body or _format_pr_findings_comment(pr)
    resp = await client.create_issue_comment(repo.owner, repo.name, pr.number, body)
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="pull_request.post_comment",
        target_type="pull_request",
        target_id=f"{repo.full_name}#{pr.number}",
        approved=True,
        details={"comment_url": resp.get("html_url")},
    )
    db.commit()
    return {"status": "comment_posted", "comment_url": resp.get("html_url")}


async def protect_default_branch(
    db: Session,
    repo: Repository,
    *,
    client: GitHubClient,
    approved: bool,
    required_approvals: int = 1,
    enforce_admins: bool = False,
    actor: str = "local-maintainer",
) -> dict[str, Any]:
    """Enable solo-maintainer-safe branch protection on the default branch after approval."""
    require_action_permission(ActionLevel.EXECUTE, approved=approved)

    await client.put_branch_protection(
        repo.owner,
        repo.name,
        repo.default_branch,
        required_approvals=required_approvals,
        enforce_admins=enforce_admins,
    )
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="governance.protect_branch",
        target_type="repository",
        target_id=f"{repo.full_name}:{repo.default_branch}",
        approved=True,
        details={"required_approvals": required_approvals, "enforce_admins": enforce_admins},
    )
    db.commit()
    return {
        "status": "branch_protected",
        "branch": repo.default_branch,
        "required_approvals": required_approvals,
        "enforce_admins": enforce_admins,
    }


async def publish_pr_check_run(
    db: Session,
    repo: Repository,
    pr: PullRequest,
    *,
    client: GitHubClient,
    approved: bool,
    head_sha: str,
    actor: str = "local-maintainer",
) -> dict[str, Any]:
    """Publish a native GitHub Check Run summarizing deterministic PR governance findings."""
    require_action_permission(ActionLevel.EXECUTE, approved=approved)

    has_blocker = any(
        f.get("severity") in ("critical", "high") for f in (pr.deterministic_findings or [])
    )
    conclusion = "action_required" if has_blocker else "success"
    summary = _format_pr_findings_comment(pr)
    resp = await client.create_check_run(
        repo.owner,
        repo.name,
        head_sha=head_sha,
        check_name="OSS Governance Gate",
        conclusion=conclusion,
        title=f"Readiness: {pr.readiness_status} (Risk {pr.risk_score}/100)",
        summary=summary,
    )
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="pull_request.publish_check_run",
        target_type="pull_request",
        target_id=f"{repo.full_name}#{pr.number}",
        approved=True,
        details={"conclusion": conclusion, "check_run_id": resp.get("id")},
    )
    db.commit()
    return {
        "status": "check_run_published",
        "conclusion": conclusion,
        "html_url": resp.get("html_url"),
    }


def _format_pr_findings_comment(pr: PullRequest) -> str:
    lines = [
        f"### OSS Maintainer OS — PR Readiness (`{pr.readiness_status}` | Risk `{pr.risk_score}/100`)",
        "",
    ]
    if pr.deterministic_findings:
        lines.append("**Deterministic Checks:**")
        for f in pr.deterministic_findings:
            lines.append(f"- **[{f.get('severity', 'info').upper()}]** {f.get('problem')} — _{f.get('suggestion')}_")
    else:
        lines.append("All deterministic policy checks passed.")
    if pr.ai_suggestions:
        lines.append("\n**Advisory Suggestions (Non-blocking):**")
        for s in pr.ai_suggestions:
            lines.append(f"- {s.get('problem')} — _{s.get('suggestion')}_")
    return "\n".join(lines)
