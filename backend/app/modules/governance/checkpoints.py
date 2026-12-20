"""Organization-grade Governance Checkpoints & Enforcement Gates."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.contribution import CommitRecord, Issue, PullRequest
from app.models.governance import GovernancePolicy
from app.models.operations import WorkflowDefinition, WorkflowExecution
from app.models.repository import Organization, Repository, RepositoryScan, SecurityFinding
from app.modules.governance.service import create_policy, evaluate_compliance
from app.modules.notifications.service import create_notification
from app.modules.workflows.service import seed_default_workflows, trigger_workflow


def ensure_org_baseline_policy(db: Session, org_login: str, actor: str = "local-maintainer") -> GovernancePolicy:
    """Ensure an organization-wide baseline governance policy exists."""
    org = db.scalar(select(Organization).where(Organization.login == org_login))
    if not org:
        org = Organization(login=org_login, name=org_login)
        db.add(org)
        db.flush()

    existing = db.scalar(
        select(GovernancePolicy).where(
            GovernancePolicy.organization_id == org.id,
            GovernancePolicy.scope == "organization",
            GovernancePolicy.is_active.is_(True),
        )
    )
    if existing:
        return existing

    return create_policy(
        db,
        name=f"{org_login} Org Baseline Governance",
        scope="organization",
        organization_id=org.id,
        rules={
            "require_conventional_commits": True,
            "require_linked_issue": True,
            "require_tests": True,
            "require_ci": True,
            "require_security_policy": True,
            "min_approvals": 1,
        },
        actor=actor,
    )


def evaluate_org_checkpoints(db: Session, repo: Repository) -> dict[str, Any]:
    """Evaluate 6 mandatory org-level checkpoints for a repository."""
    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    docs = (latest_scan.documentation_status if latest_scan else None) or {}
    gh = (latest_scan.github_config_status if latest_scan else None) or {}
    qual = (latest_scan.quality_metrics if latest_scan else None) or {}

    compliance = evaluate_compliance(db, repo)
    open_prs = list(
        db.scalars(select(PullRequest).where(PullRequest.repository_id == repo.id, PullRequest.state == "open"))
    )
    open_issues = list(
        db.scalars(select(Issue).where(Issue.repository_id == repo.id, Issue.state == "open"))
    )
    commits = list(db.scalars(select(CommitRecord).where(CommitRecord.repository_id == repo.id)))
    crit_sec = list(
        db.scalars(
            select(SecurityFinding).where(
                SecurityFinding.repository_id == repo.id,
                SecurityFinding.status == "open",
                SecurityFinding.severity == "critical",
            )
        )
    )

    has_contributions = len(open_prs) > 0 or len(open_issues) > 0 or len(commits) > 0
    conv_ok = (
        sum(1 for c in commits if c.is_conventional) / len(commits) >= 0.7 if commits else True
    )
    pr_checks_ok = all(
        c["status"] in ("pass", "exempt")
        for c in compliance["checks"]
        if c["rule"] in ("branch_naming_regex", "pr_title_regex")
    )

    checkpoints = [
        {
            "id": "CP1_GOVERNANCE_DOCS",
            "name": "Contribution & Conduct Documentation",
            "passed": bool(docs.get("has_contributing") and docs.get("has_code_of_conduct") and docs.get("has_security_policy")),
            "evidence": (
                f"CONTRIBUTING={docs.get('has_contributing', False)}, "
                f"CoC={docs.get('has_code_of_conduct', False)}, "
                f"SECURITY={docs.get('has_security_policy', False)}"
            ),
            "remediation": "Generate & add CONTRIBUTING.md, CODE_OF_CONDUCT.md, and SECURITY.md.",
        },
        {
            "id": "CP2_TEMPLATES_AND_OWNERSHIP",
            "name": "Issue/PR Templates & CODEOWNERS",
            "passed": bool(gh.get("has_pr_template") and gh.get("has_issue_templates") and gh.get("has_codeowners")),
            "evidence": (
                f"PR_TEMPLATE={gh.get('has_pr_template', False)}, "
                f"ISSUE_TEMPLATE={gh.get('has_issue_templates', False)}, "
                f"CODEOWNERS={gh.get('has_codeowners', False)}"
            ),
            "remediation": "Add .github/PULL_REQUEST_TEMPLATE.md, .github/ISSUE_TEMPLATE/, and .github/CODEOWNERS.",
        },
        {
            "id": "CP3_CI_AND_TESTS",
            "name": "Automated Tests & CI Gate",
            "passed": bool(qual.get("has_tests") and gh.get("has_ci")),
            "evidence": f"has_tests={qual.get('has_tests', False)}, has_ci={gh.get('has_ci', False)}",
            "remediation": "Add automated tests and .github/workflows/ci.yml.",
        },
        {
            "id": "CP4_COMMIT_AND_BRANCH_DISCIPLINE",
            "name": "Conventional Commits & Branch Policy",
            "passed": bool(conv_ok and pr_checks_ok),
            "evidence": f"conventional_commits_ok={conv_ok}, open_pr_rules_ok={pr_checks_ok}",
            "remediation": "Enforce feat:/fix:/docs: commit & branch naming conventions.",
        },
        {
            "id": "CP5_SECURITY_HYGIENE",
            "name": "Security Policy & Zero Critical Findings",
            "passed": bool(len(crit_sec) == 0 and docs.get("has_security_policy") and gh.get("has_dependabot")),
            "evidence": (
                f"critical_findings={len(crit_sec)}, "
                f"SECURITY={docs.get('has_security_policy', False)}, "
                f"Dependabot={gh.get('has_dependabot', False)}"
            ),
            "remediation": "Resolve critical security findings and add .github/dependabot.yml.",
        },
        {
            "id": "CP6_HUMAN_APPROVAL_GATE",
            "name": "Maintainer Review & Branch Protection",
            "passed": bool(gh.get("branch_protection_enabled") or compliance["effective_rules"].get("min_approvals", 0) >= 1),
            "evidence": (
                f"branch_protection={gh.get('branch_protection_enabled', False)}, "
                f"min_approvals={compliance['effective_rules'].get('min_approvals', 0)}"
            ),
            "remediation": "Enable GitHub branch protection requiring >= 1 human approval.",
        },
    ]

    passed_count = sum(1 for cp in checkpoints if cp["passed"])
    return {
        "repository_id": repo.id,
        "full_name": repo.full_name,
        "has_active_contributions": has_contributions,
        "open_issues_count": len(open_issues),
        "open_prs_count": len(open_prs),
        "checkpoints_passed": passed_count,
        "checkpoints_total": len(checkpoints),
        "org_compliant": passed_count == len(checkpoints),
        "compliance_rate": compliance["compliance_rate"],
        "checkpoints": checkpoints,
    }


async def enforce_org_checkpoints_for_repo(
    db: Session,
    repo: Repository,
    *,
    settings: Settings,
    actor: str = "local-maintainer",
) -> dict[str, Any]:
    """Evaluate checkpoints and create an approval-gated workflow + alert if any fail."""
    ensure_org_baseline_policy(db, repo.owner, actor=actor)
    report = evaluate_org_checkpoints(db, repo)
    failed = [cp for cp in report["checkpoints"] if not cp["passed"]]

    execution_id: int | None = None
    if failed:
        seed_default_workflows(db)
        wf = db.scalar(select(WorkflowDefinition).order_by(WorkflowDefinition.id.asc()).limit(1))
        if wf:
            # Reuse existing awaiting_approval execution for this repo to prevent queue flooding.
            existing_exec = db.scalar(
                select(WorkflowExecution)
                .where(
                    WorkflowExecution.workflow_id == wf.id,
                    WorkflowExecution.repository_id == repo.id,
                    WorkflowExecution.status == "awaiting_approval",
                )
                .order_by(WorkflowExecution.id.desc())
                .limit(1)
            )
            if existing_exec:
                execution_id = existing_exec.id
            else:
                exec_row = trigger_workflow(
                    db,
                    wf,
                    repository_id=repo.id,
                    trigger_payload={
                        "reason": "org_checkpoint_gate",
                        "failed_checkpoints": [f["id"] for f in failed],
                    },
                    actor=actor,
                )
                execution_id = exec_row.id

        await create_notification(
            db,
            dedup_key=f"org_checkpoint:{repo.id}:{len(failed)}",
            event_type="policy_violation",
            severity="high" if report["has_active_contributions"] else "medium",
            title=f"{repo.full_name} failed {len(failed)}/{report['checkpoints_total']} org checkpoints",
            context=", ".join(f["id"] for f in failed),
            recommended_action="Review generated governance previews and approve remediation workflow.",
            repository_id=repo.id,
            github_url=repo.html_url,
            settings=settings,
        )

    report["approval_execution_id"] = execution_id
    return report
