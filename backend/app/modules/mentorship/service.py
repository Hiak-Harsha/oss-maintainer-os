"""Contributor Mentorship Engine: onboarding, skill-based issue matching, and teaching guides."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contribution import Contributor, ContributorSkill, Issue
from app.models.repository import Repository, RepositoryScan


def recommend_issues_for_contributor(
    db: Session,
    contributor: Contributor,
    *,
    repository_id: int | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Rank open issues for a contributor with explainable difficulty & skill match."""
    stmt = select(Issue).where(Issue.state == "open")
    if repository_id is not None:
        stmt = stmt.where(Issue.repository_id == repository_id)
    issues = list(db.scalars(stmt))

    skills = {
        s.skill_name.lower()
        for s in db.scalars(
            select(ContributorSkill).where(ContributorSkill.contributor_id == contributor.id)
        )
    }
    skills |= {i.lower() for i in (contributor.interests or [])}

    exp_rank = {"beginner": 0, "intermediate": 1, "advanced": 2, "expert": 3}
    c_rank = exp_rank.get(contributor.experience_level, 0)

    scored: list[dict[str, Any]] = []
    for issue in issues:
        i_skills = {s.lower() for s in (issue.required_skills or [])}
        overlap = sorted(skills & i_skills)
        i_rank = exp_rank.get(issue.difficulty, 1)
        diff_gap = abs(c_rank - i_rank)

        match_score = (
            50.0
            + (len(overlap) * 15.0)
            - (diff_gap * 12.0)
            + (10.0 if issue.quality_score >= 70 else 0.0)
        )
        if issue.category == "security" and c_rank < 2:
            match_score -= 25.0

        scored.append(
            {
                "issue_id": issue.id,
                "repository_id": issue.repository_id,
                "number": issue.number,
                "title": issue.title,
                "difficulty": issue.difficulty,
                "category": issue.category,
                "match_score": round(max(0.0, min(100.0, match_score)), 1),
                "skill_overlap": overlap,
                "difficulty_rationale": (
                    f"Rated '{issue.difficulty}' based on category '{issue.category}', "
                    f"{len(issue.affected_modules or [])} referenced module(s), and required skills {issue.required_skills}."
                ),
            }
        )

    scored.sort(key=lambda x: x["match_score"], reverse=True)
    return scored[:limit]


def generate_onboarding_guide(
    db: Session,
    repo: Repository,
    contributor: Contributor,
) -> dict[str, Any]:
    """Generate a tailored onboarding plan for a contributor joining a repository."""
    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    stacks = latest_scan.detected_stacks if latest_scan else [repo.primary_language or "unknown"]
    top_entries = (
        (latest_scan.structure_summary or {}).get("top_level_entries", []) if latest_scan else []
    )
    recommended = recommend_issues_for_contributor(db, contributor, repository_id=repo.id, limit=3)

    contributor.onboarding_status = "in_progress"
    db.commit()

    return {
        "repository": repo.full_name,
        "contributor": contributor.login,
        "detected_stacks": stacks,
        "architecture_overview": f"Top-level layout: {', '.join(top_entries) if top_entries else 'Sync/scan repository to index files.'}",
        "local_setup_steps": [
            f"Fork and clone {repo.html_url}",
            "Review README.md and .env.example (if present) to configure local environment",
            "Run the existing test suite before making changes",
        ],
        "contribution_guidelines": [
            "Create a topic branch (e.g., feat/<topic> or fix/<bug>)",
            "Follow Conventional Commits and repository linting rules",
            "Reference the target issue in your PR description (Fixes #<number>)",
        ],
        "recommended_issues": recommended,
        "pre_pr_checklist": [
            "All existing and new tests pass",
            "Linter and type checks pass",
            "No unrelated files or secrets included in diff",
        ],
    }


def generate_issue_mentorship_guide(issue: Issue, repo: Repository) -> dict[str, Any]:
    """Provide teaching-oriented guidance for an assigned issue without writing the full patch."""
    return {
        "issue_number": issue.number,
        "title": issue.title,
        "repository": repo.full_name,
        "problem_explanation": issue.body[:400] if issue.body else issue.title,
        "relevant_locations": issue.affected_modules
        or ["Inspect top-level source modules and tests/"],
        "suggested_investigation": [
            "Reproduce the current behavior with a minimal test case.",
            "Trace the entry point and data flow in the affected modules.",
            "Check existing tests for similar edge cases and conventions.",
        ],
        "potential_edge_cases": [
            "Empty or malformed input",
            "Permission/authorization boundaries",
            "Backward compatibility with existing callers",
        ],
        "expected_tests": [
            "Unit test covering the happy path and edge cases",
            "Regression test proving the issue is resolved",
        ],
        "acceptance_criteria": [
            "Root cause addressed cleanly without duplicating logic",
            "Automated tests and linters pass",
            "Documentation updated if public behavior changed",
        ],
    }
