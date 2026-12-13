"""PR Intelligence Engine: deterministic diff analysis, CI correlation, and review readiness."""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.contribution import CIRun, PRReview, PullRequest
from app.models.repository import Repository
from app.modules.governance.service import resolve_effective_rules

DEPENDENCY_FILES = {
    "pyproject.toml",
    "requirements.txt",
    "package.json",
    "package-lock.json",
    "poetry.lock",
}
SECURITY_PATCH_RE = re.compile(
    r"(eval\(|exec\(|shell\s*=\s*True|gh[pousr]_[A-Za-z0-9_]{10,}|sk-[A-Za-z0-9]{16,})"
)


async def analyze_pull_request(
    db: Session,
    repo: Repository,
    pr: PullRequest,
    *,
    client: GitHubClient | None = None,
    files_override: list[dict[str, Any]] | None = None,
) -> PullRequest:
    """Analyze a PR, separating deterministic findings from AI/heuristic suggestions."""
    rules = resolve_effective_rules(db, repo)
    files: list[dict[str, Any]] = files_override or []

    if not files and client is not None:
        try:
            files = await client.get_pull_request_files(repo.owner, repo.name, pr.number)
        except GitHubAPIError:
            files = []

    if files:
        pr.changed_files_count = len(files)
        pr.additions = sum(int(f.get("additions", 0)) for f in files)
        pr.deletions = sum(int(f.get("deletions", 0)) for f in files)

    latest_ci = db.scalar(
        select(CIRun)
        .where(CIRun.repository_id == repo.id, CIRun.branch == pr.head_branch)
        .order_by(CIRun.id.desc())
        .limit(1)
    )
    if latest_ci:
        pr.ci_status = latest_ci.conclusion or latest_ci.status

    deterministic_findings: list[dict[str, Any]] = []
    ai_suggestions: list[dict[str, Any]] = []

    # 1. Branch naming rule
    branch_re = re.compile(rules.get("branch_naming_regex", r".+"))
    if pr.head_branch and not branch_re.match(pr.head_branch):
        deterministic_findings.append(
            {
                "type": "deterministic",
                "file": None,
                "line": None,
                "severity": "low",
                "confidence": 1.0,
                "problem": f"Branch '{pr.head_branch}' does not match repository naming policy.",
                "evidence": f"Pattern: {rules.get('branch_naming_regex')}",
                "suggestion": "Rename branch to feat/<name>, fix/<name>, or docs/<name>.",
            }
        )

    # 2. PR title rule
    title_re = re.compile(rules.get("pr_title_regex", r".+"))
    if not title_re.match(pr.title):
        deterministic_findings.append(
            {
                "type": "deterministic",
                "file": None,
                "line": None,
                "severity": "low",
                "confidence": 1.0,
                "problem": "PR title does not follow Conventional Commits format.",
                "evidence": f"Title: '{pr.title}'",
                "suggestion": "Prefix title with feat:, fix:, docs:, refactor:, or test:.",
            }
        )

    # 3. Linked issue
    if rules.get("require_linked_issue") and not pr.linked_issue_numbers:
        deterministic_findings.append(
            {
                "type": "deterministic",
                "file": None,
                "line": None,
                "severity": "medium",
                "confidence": 1.0,
                "problem": "No linked issue referenced in PR description.",
                "evidence": "Expected '#<issue_number>' in PR body.",
                "suggestion": "Add 'Fixes #<number>' to link this PR to an issue.",
            }
        )

    # 4. File-level deterministic checks
    filenames = [f.get("filename", "") for f in files]
    has_code_changes = any(
        fn.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".ps1", ".kt")) for fn in filenames
    )
    has_test_changes = any("test" in fn.lower() for fn in filenames)
    if has_code_changes and not has_test_changes and rules.get("require_tests", True):
        deterministic_findings.append(
            {
                "type": "deterministic",
                "file": filenames[0] if filenames else None,
                "line": None,
                "severity": "high",
                "confidence": 0.95,
                "problem": "Source code modified without accompanying test changes.",
                "evidence": f"Changed files: {filenames[:5]}",
                "suggestion": "Add or update unit/integration tests covering the modified behavior.",
            }
        )

    for f in files:
        fn = f.get("filename", "")
        base_name = fn.split("/")[-1]
        patch = f.get("patch") or ""
        if base_name in DEPENDENCY_FILES:
            deterministic_findings.append(
                {
                    "type": "deterministic",
                    "file": fn,
                    "line": None,
                    "severity": "medium",
                    "confidence": 1.0,
                    "problem": f"Dependency manifest '{fn}' modified.",
                    "evidence": f"+{f.get('additions', 0)}/-{f.get('deletions', 0)} lines",
                    "suggestion": "Verify license compatibility and run dependency vulnerability audit.",
                }
            )
        match = SECURITY_PATCH_RE.search(patch)
        if match:
            deterministic_findings.append(
                {
                    "type": "deterministic",
                    "file": fn,
                    "line": 1,
                    "severity": "critical",
                    "confidence": 0.92,
                    "problem": "Potentially unsafe pattern or credential detected in diff.",
                    "evidence": f"Matched pattern in {fn}",
                    "suggestion": "Remove hardcoded secrets and avoid eval/exec/shell=True.",
                }
            )

    # 5. Diff size & CI checks
    total_changes = pr.additions + pr.deletions
    if total_changes > 500:
        ai_suggestions.append(
            {
                "type": "advisory",
                "file": None,
                "severity": "medium",
                "confidence": 0.8,
                "problem": f"Large PR diff ({total_changes} lines changed) increases review risk.",
                "suggestion": "Consider splitting into smaller, focused PRs for safer review.",
            }
        )

    if pr.ci_status in ("failure", "timed_out", "cancelled"):
        deterministic_findings.append(
            {
                "type": "deterministic",
                "file": None,
                "line": None,
                "severity": "critical",
                "confidence": 1.0,
                "problem": f"CI pipeline status is '{pr.ci_status}'.",
                "evidence": f"Branch '{pr.head_branch}' latest CI conclusion: {pr.ci_status}",
                "suggestion": "Fix failing CI checks before human review.",
            }
        )

    # Compute risk score & readiness status
    sev_weights = {"critical": 35.0, "high": 20.0, "medium": 10.0, "low": 4.0}
    risk_score = min(
        100.0,
        sum(sev_weights.get(f["severity"], 5.0) for f in deterministic_findings)
        + (15.0 if total_changes > 500 else 0.0),
    )

    if pr.ci_status in ("failure", "timed_out", "cancelled"):
        readiness = "blocked_by_ci"
    elif any(f["severity"] == "critical" for f in deterministic_findings):
        readiness = "potentially_risky"
    elif any(f["severity"] == "high" for f in deterministic_findings):
        readiness = "changes_requested"
    elif deterministic_findings:
        readiness = "missing_requirements"
    else:
        readiness = "ready_for_human_review"

    pr.deterministic_findings = deterministic_findings
    pr.ai_suggestions = ai_suggestions
    pr.risk_score = round(risk_score, 1)
    pr.readiness_status = readiness
    db.commit()
    db.refresh(pr)
    return pr


def record_pr_review(
    db: Session,
    pr: PullRequest,
    *,
    reviewer_login: str,
    review_state: str,
    summary: str,
    checklist_results: dict[str, bool],
) -> PRReview:
    """Record a human/assisted review checklist locally (never auto-merges on GitHub)."""
    review = PRReview(
        pull_request_id=pr.id,
        reviewer_login=reviewer_login,
        review_state=review_state,
        summary=summary,
        checklist_results=checklist_results,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review
