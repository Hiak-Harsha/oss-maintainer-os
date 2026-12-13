"""14-Criterion Contribution Readiness Auditor with measurable evidence and remediation."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contribution import Issue
from app.models.repository import ReadinessAssessment, Repository, RepositoryScan


@dataclass(frozen=True)
class CriterionEvaluation:
    id: str
    name: str
    category: str
    weight: float
    score: float
    status: str
    severity: str
    confidence: float
    evidence: str
    remediation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "weight": self.weight,
            "score": round(self.score, 2),
            "status": self.status,
            "severity": self.severity,
            "confidence": self.confidence,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


def evaluate_readiness(db: Session, repo: Repository, scan: RepositoryScan) -> ReadinessAssessment:
    """Evaluate all 14 contribution readiness criteria from deterministic scan + DB evidence."""
    docs = scan.documentation_status or {}
    gh = scan.github_config_status or {}
    qual = scan.quality_metrics or {}
    struct = scan.structure_summary or {}

    issues = list(
        db.scalars(select(Issue).where(Issue.repository_id == repo.id, Issue.state == "open"))
    )
    good_first_issues = [
        i
        for i in issues
        if i.is_good_first_issue
        or any(
            "good first issue" in lbl.lower() or "beginner" in lbl.lower()
            for lbl in (i.labels or [])
        )
    ]
    avg_issue_quality = (
        sum(i.quality_score for i in issues) / len(issues)
        if issues
        else (70.0 if gh.get("has_issue_templates") else 40.0)
    )

    criteria: list[CriterionEvaluation] = [
        CriterionEvaluation(
            id="C01",
            name="Understandable to a newcomer",
            category="documentation",
            weight=8.0,
            score=8.0
            if (docs.get("has_readme") and docs.get("has_overview"))
            else (4.0 if docs.get("has_readme") else 0.0),
            status="pass"
            if (docs.get("has_readme") and docs.get("has_overview"))
            else ("partial" if docs.get("has_readme") else "fail"),
            severity="high",
            confidence=0.95,
            evidence=f"README present={docs.get('has_readme')}, overview_length_ok={docs.get('has_overview')}",
            remediation="Add a clear project summary, problem statement, and key capabilities to README.md.",
        ),
        CriterionEvaluation(
            id="C02",
            name="Installable and runnable without maintainer help",
            category="development_setup",
            weight=8.0,
            score=8.0 if docs.get("has_install") else 0.0,
            status="pass" if docs.get("has_install") else "fail",
            severity="high",
            confidence=0.92,
            evidence=f"Installation/Quickstart section in README={docs.get('has_install')}",
            remediation="Document exact prerequisites, install commands, and run instructions in README.md.",
        ),
        CriterionEvaluation(
            id="C03",
            name="Development environment instructions complete",
            category="development_setup",
            weight=7.0,
            score=7.0
            if (docs.get("has_setup") and docs.get("has_env_example"))
            else (4.0 if (docs.get("has_setup") or docs.get("has_env_example")) else 0.0),
            status="pass"
            if (docs.get("has_setup") and docs.get("has_env_example"))
            else ("partial" if (docs.get("has_setup") or docs.get("has_env_example")) else "fail"),
            severity="medium",
            confidence=0.90,
            evidence=f"Setup docs={docs.get('has_setup')}, .env.example={docs.get('has_env_example')}",
            remediation="Provide .env.example and local dev setup steps.",
        ),
        CriterionEvaluation(
            id="C04",
            name="Contribution rules documented",
            category="contribution_policies",
            weight=8.0,
            score=8.0 if docs.get("has_contributing") else 0.0,
            status="pass" if docs.get("has_contributing") else "fail",
            severity="high",
            confidence=0.98,
            evidence=f"CONTRIBUTING.md present={docs.get('has_contributing')}",
            remediation="Create CONTRIBUTING.md covering branch naming, commits, tests, and PR expectations.",
        ),
        CriterionEvaluation(
            id="C05",
            name="Issue descriptions informative",
            category="issue_hygiene",
            weight=6.0,
            score=6.0
            if (gh.get("has_issue_templates") and avg_issue_quality >= 60)
            else (3.0 if (gh.get("has_issue_templates") or avg_issue_quality >= 60) else 0.0),
            status="pass"
            if (gh.get("has_issue_templates") and avg_issue_quality >= 60)
            else (
                "partial" if (gh.get("has_issue_templates") or avg_issue_quality >= 60) else "fail"
            ),
            severity="medium",
            confidence=0.85,
            evidence=f"Issue templates={gh.get('has_issue_templates')}, open_issues={len(issues)}, avg_quality={avg_issue_quality:.1f}",
            remediation="Add .github/ISSUE_TEMPLATE forms for bug reports and feature requests.",
        ),
        CriterionEvaluation(
            id="C06",
            name="Beginner-friendly issues available",
            category="issue_hygiene",
            weight=6.0,
            score=6.0 if len(good_first_issues) > 0 else 0.0,
            status="pass" if len(good_first_issues) > 0 else "fail",
            severity="medium",
            confidence=0.95,
            evidence=f"Open good-first-issue count={len(good_first_issues)}",
            remediation="Label or create 2-3 scoped, well-specified 'good first issue' tasks.",
        ),
        CriterionEvaluation(
            id="C07",
            name="Testing process reproducible",
            category="testing",
            weight=9.0,
            score=9.0 if qual.get("has_tests") else 0.0,
            status="pass" if qual.get("has_tests") else "fail",
            severity="critical",
            confidence=0.96,
            evidence=f"Test suite detected={qual.get('has_tests')}",
            remediation="Add automated unit/integration tests and document the test command.",
        ),
        CriterionEvaluation(
            id="C08",
            name="Pull requests validated automatically",
            category="ci_cd",
            weight=9.0,
            score=9.0 if gh.get("has_ci") else 0.0,
            status="pass" if gh.get("has_ci") else "fail",
            severity="critical",
            confidence=0.98,
            evidence=f"GitHub Actions workflows={gh.get('workflows', [])}",
            remediation="Add a .github/workflows/ci.yml pipeline running tests and linting on pull requests.",
        ),
        CriterionEvaluation(
            id="C09",
            name="Coding conventions established",
            category="testing",
            weight=7.0,
            score=7.0
            if (qual.get("has_linter") and qual.get("has_typecheck"))
            else (4.0 if (qual.get("has_linter") or qual.get("has_typecheck")) else 0.0),
            status="pass"
            if (qual.get("has_linter") and qual.get("has_typecheck"))
            else ("partial" if (qual.get("has_linter") or qual.get("has_typecheck")) else "fail"),
            severity="medium",
            confidence=0.90,
            evidence=f"Linter={qual.get('has_linter')}, Typecheck={qual.get('has_typecheck')}",
            remediation="Configure Ruff/ESLint and mypy/TypeScript checks in project config and CI.",
        ),
        CriterionEvaluation(
            id="C10",
            name="Clear review and merge process",
            category="contribution_policies",
            weight=7.0,
            score=7.0
            if (gh.get("has_pr_template") and gh.get("branch_protection_enabled"))
            else (
                3.5 if (gh.get("has_pr_template") or gh.get("branch_protection_enabled")) else 0.0
            ),
            status="pass"
            if (gh.get("has_pr_template") and gh.get("branch_protection_enabled"))
            else (
                "partial"
                if (gh.get("has_pr_template") or gh.get("branch_protection_enabled"))
                else "fail"
            ),
            severity="medium",
            confidence=0.90,
            evidence=f"PR template={gh.get('has_pr_template')}, branch_protection={gh.get('branch_protection_enabled')}",
            remediation="Add .github/PULL_REQUEST_TEMPLATE.md and enable branch protection on the default branch.",
        ),
        CriterionEvaluation(
            id="C11",
            name="Security and dependency policies present",
            category="security",
            weight=8.0,
            score=8.0
            if (docs.get("has_security_policy") and gh.get("has_dependabot"))
            else (4.0 if (docs.get("has_security_policy") or gh.get("has_dependabot")) else 0.0),
            status="pass"
            if (docs.get("has_security_policy") and gh.get("has_dependabot"))
            else (
                "partial"
                if (docs.get("has_security_policy") or gh.get("has_dependabot"))
                else "fail"
            ),
            severity="high",
            confidence=0.95,
            evidence=f"SECURITY.md={docs.get('has_security_policy')}, Dependabot={gh.get('has_dependabot')}",
            remediation="Add SECURITY.md and .github/dependabot.yml for automated dependency alerts.",
        ),
        CriterionEvaluation(
            id="C12",
            name="Architecture decisions documented",
            category="documentation",
            weight=6.0,
            score=6.0
            if (
                docs.get("has_architecture")
                or docs.get("has_docs_dir")
                or struct.get("has_modular_dirs")
            )
            else 0.0,
            status="pass"
            if (docs.get("has_architecture") or docs.get("has_docs_dir"))
            else ("partial" if struct.get("has_modular_dirs") else "fail"),
            severity="low",
            confidence=0.85,
            evidence=f"Architecture in README={docs.get('has_architecture')}, docs/={docs.get('has_docs_dir')}",
            remediation="Document system architecture and module boundaries in README.md or docs/architecture.md.",
        ),
        CriterionEvaluation(
            id="C13",
            name="Clear communication channel & conduct",
            category="contribution_policies",
            weight=5.0,
            score=5.0 if docs.get("has_code_of_conduct") else 0.0,
            status="pass" if docs.get("has_code_of_conduct") else "fail",
            severity="low",
            confidence=0.98,
            evidence=f"CODE_OF_CONDUCT.md={docs.get('has_code_of_conduct')}",
            remediation="Add CODE_OF_CONDUCT.md (e.g., Contributor Covenant) and link discussion channels.",
        ),
        CriterionEvaluation(
            id="C14",
            name="Maintainers and ownership defined",
            category="contribution_policies",
            weight=6.0,
            score=6.0 if gh.get("has_codeowners") else 0.0,
            status="pass" if gh.get("has_codeowners") else "fail",
            severity="medium",
            confidence=0.98,
            evidence=f"CODEOWNERS={gh.get('has_codeowners')}",
            remediation="Add .github/CODEOWNERS to clarify review ownership.",
        ),
    ]

    total_weight = sum(c.weight for c in criteria)
    overall_score = (
        round((sum(c.score for c in criteria) / total_weight) * 100.0, 1) if total_weight else 0.0
    )

    category_totals: dict[str, list[float]] = {}
    for c in criteria:
        pct = (c.score / c.weight) * 100.0 if c.weight else 0.0
        category_totals.setdefault(c.category, []).append(pct)
    category_scores = {k: round(sum(v) / len(v), 1) for k, v in category_totals.items()}

    if overall_score >= 85:
        tier = "production_ready"
    elif overall_score >= 70:
        tier = "contributor_ready"
    elif overall_score >= 45:
        tier = "needs_hardening"
    else:
        tier = "not_ready"

    critical_blockers = [
        f"{c.id} {c.name}: {c.remediation}"
        for c in criteria
        if c.status == "fail" and c.severity in ("critical", "high")
    ]
    missing_docs = [
        c.name for c in criteria if c.category == "documentation" and c.status != "pass"
    ]
    missing_automation = [
        c.name for c in criteria if c.category in ("ci_cd", "testing") and c.status != "pass"
    ]
    missing_policies = [
        c.name
        for c in criteria
        if c.category in ("contribution_policies", "security") and c.status != "pass"
    ]

    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    remediation_plan = [
        {
            "order": idx + 1,
            "criterion_id": c.id,
            "title": c.name,
            "severity": c.severity,
            "action": c.remediation,
        }
        for idx, c in enumerate(
            sorted(
                [c for c in criteria if c.status != "pass"],
                key=lambda x: (severity_rank.get(x.severity, 9), -x.weight),
            )
        )
    ]

    assessment = ReadinessAssessment(
        repository_id=repo.id,
        overall_score=overall_score,
        readiness_tier=tier,
        category_scores=category_scores,
        criteria_results=[c.to_dict() for c in criteria],
        critical_blockers=critical_blockers,
        missing_docs=missing_docs,
        missing_automation=missing_automation,
        missing_policies=missing_policies,
        remediation_plan=remediation_plan,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment
