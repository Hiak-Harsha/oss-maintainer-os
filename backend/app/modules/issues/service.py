"""Deterministic Issue Classification and Quality Auditor."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contribution import Issue
from app.models.repository import Repository

FILE_REF_RE = re.compile(r"([a-zA-Z0-9_./-]+\.(?:py|ts|tsx|js|jsx|md|yml|yaml|ps1|sql))")


def audit_and_classify_issue(issue: Issue, repo: Repository) -> Issue:
    """Classify an issue and audit its quality without modifying GitHub state."""
    text = f"{issue.title}\n{issue.body}".lower()
    labels_lower = {lbl.lower() for lbl in (issue.labels or [])}

    # 1. Category
    if "security" in labels_lower or any(
        k in text for k in ("idor", "bola", "xss", "sqli", "cve", "vulnerability", "auth bypass")
    ):
        category = "security"
    elif "bug" in labels_lower or any(
        k in text for k in ("bug", "error", "exception", "crash", "broken", "fail")
    ):
        category = "bug"
    elif (
        "documentation" in labels_lower
        or "docs" in labels_lower
        or any(k in text for k in ("readme", "docs", "typo", "documentation"))
    ):
        category = "docs"
    elif (
        "enhancement" in labels_lower
        or "feature" in labels_lower
        or any(k in text for k in ("add ", "support ", "implement ", "feature"))
    ):
        category = "feature"
    else:
        category = "triage"

    # 2. Severity & Priority
    if category == "security" or "[critical]" in text or "critical" in labels_lower:
        severity, priority = "critical", "critical"
    elif "[high]" in text or "high" in labels_lower or "crash" in text:
        severity, priority = "high", "high"
    elif category == "docs" or "low" in labels_lower:
        severity, priority = "low", "low"
    else:
        severity, priority = "medium", "medium"

    # 3. Difficulty & Skills
    is_gfi = "good first issue" in labels_lower or "beginner" in labels_lower
    if is_gfi or category == "docs":
        difficulty = "beginner"
    elif category == "security" or "architecture" in text or "migration" in text:
        difficulty = "advanced"
    elif len(FILE_REF_RE.findall(issue.body or "")) > 3:
        difficulty = "advanced"
    else:
        difficulty = "intermediate"

    skills: list[str] = []
    if repo.primary_language:
        skills.append(repo.primary_language.lower())
    for kw, skill in (
        ("pytest", "testing"),
        ("fastapi", "fastapi"),
        ("react", "react"),
        ("typescript", "typescript"),
        ("sql", "sql"),
        ("docker", "docker"),
        ("auth", "security"),
    ):
        if kw in text and skill not in skills:
            skills.append(skill)

    modules = sorted(set(FILE_REF_RE.findall(issue.body or "")))[:8]

    # 4. Quality Audit
    missing: list[str] = []
    body_text = (issue.body or "").strip()
    score = 100.0

    if len(body_text) < 40:
        missing.append("clear_problem_description")
        score -= 35.0
    if category == "bug":
        if not any(k in text for k in ("steps", "reproduce", "repro")):
            missing.append("reproduction_steps")
            score -= 20.0
        if not any(k in text for k in ("expected", "actual")):
            missing.append("expected_vs_actual_behavior")
            score -= 15.0
    if not any(
        k in text for k in ("version", "os", "python", "node", "browser", "env", "endpoint", "file")
    ):
        missing.append("environment_or_context_details")
        score -= 15.0
    if not any(k in text for k in ("acceptance", "criteria", "should", "must")):
        missing.append("acceptance_criteria")
        score -= 15.0

    score = max(0.0, round(score, 1))
    now = datetime.now(UTC)
    updated_at = issue.github_updated_at
    if updated_at and updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=UTC)
    is_stale = bool(
        issue.state == "open" and updated_at and (now - updated_at) > timedelta(days=60)
    )

    if category == "security":
        recommended_action = "Triage immediately with maintainer security review."
    elif missing:
        recommended_action = f"Request clarification: {', '.join(missing)}."
    elif difficulty == "beginner":
        recommended_action = "Label as 'good first issue' and match to newcomer contributors."
    else:
        recommended_action = "Ready for contributor assignment."

    issue.category = category
    issue.severity = severity
    issue.priority = priority
    issue.difficulty = difficulty
    issue.required_skills = skills
    issue.affected_modules = modules
    issue.quality_score = score
    issue.missing_information = missing
    issue.recommended_action = recommended_action
    issue.is_good_first_issue = is_gfi or (difficulty == "beginner" and score >= 65.0)
    issue.is_stale = is_stale
    return issue


def audit_repository_issues(db: Session, repo: Repository) -> list[Issue]:
    issues = list(db.scalars(select(Issue).where(Issue.repository_id == repo.id)))
    for issue in issues:
        audit_and_classify_issue(issue, repo)
    db.commit()
    return issues


def suggest_issue_improvement(issue: Issue) -> dict[str, Any]:
    """Generate a structured improvement suggestion without modifying GitHub."""
    return {
        "issue_id": issue.id,
        "number": issue.number,
        "quality_score": issue.quality_score,
        "missing_information": issue.missing_information,
        "suggested_template": (
            f"### Problem Summary\n{issue.title}\n\n"
            "### Steps to Reproduce / Context\n- ...\n\n"
            "### Expected Behavior\n- ...\n\n"
            "### Acceptance Criteria\n- [ ] Root cause verified\n- [ ] Regression test added\n"
        ),
    }


def draft_good_first_issues(db: Session, repo: Repository) -> list[dict[str, Any]]:
    """Draft evidence-backed 'good first issue' proposals from repo scan & AST metrics."""
    from app.models.repository import RepositoryScan

    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    docs = (latest_scan.documentation_status if latest_scan else None) or {}
    qual = (latest_scan.quality_metrics if latest_scan else None) or {}
    ast_info = qual.get("ast_analysis") or {}
    drafts: list[dict[str, Any]] = []

    if not docs.get("has_troubleshooting"):
        drafts.append(
            {
                "title": "docs: add Troubleshooting & FAQ section to README.md",
                "labels": ["good first issue", "documentation"],
                "difficulty": "beginner",
                "rationale": "Scanner detected no troubleshooting/FAQ section in README.md.",
                "acceptance_criteria": [
                    "Document top 3 setup/runtime errors and exact fixes.",
                    "Verify markdown links render cleanly.",
                ],
            }
        )
    if ast_info.get("missing_public_docstrings", 0) > 0:
        drafts.append(
            {
                "title": "docs: add concise docstrings to public Python functions",
                "labels": ["good first issue", "documentation"],
                "difficulty": "beginner",
                "rationale": (
                    f"AST scan found {ast_info['missing_public_docstrings']} public function(s) "
                    "without docstrings."
                ),
                "acceptance_criteria": [
                    "Add clear 1-line docstrings to at least 5 public functions.",
                    "Ensure ruff and pytest still pass.",
                ],
            }
        )
    if ast_info.get("bare_excepts_count", 0) > 0:
        drafts.append(
            {
                "title": "fix: replace bare except clauses with explicit exception types",
                "labels": ["good first issue", "bug"],
                "difficulty": "beginner",
                "rationale": (
                    f"AST scan found {ast_info['bare_excepts_count']} bare except block(s)."
                ),
                "acceptance_criteria": [
                    "Catch specific exception types instead of bare `except:`.",
                    "Add or verify tests covering error handling.",
                ],
            }
        )
    if not qual.get("has_tests"):
        drafts.append(
            {
                "title": "test: add baseline smoke unit test suite",
                "labels": ["good first issue", "enhancement"],
                "difficulty": "beginner",
                "rationale": "No automated test suite was detected in the latest repository scan.",
                "acceptance_criteria": [
                    "Add a passing unit test covering one core module.",
                    "Document the test command in README.md.",
                ],
            }
        )
    if not drafts:
        drafts.append(
            {
                "title": "docs: add a newcomer walkthrough example for first-time contributors",
                "labels": ["good first issue", "documentation"],
                "difficulty": "beginner",
                "rationale": "Repository hygiene is already strong; a worked example lowers onboarding friction.",
                "acceptance_criteria": [
                    "Add a concise runnable example under docs/ or examples/.",
                    "Link it from README.md.",
                ],
            }
        )
    return drafts
