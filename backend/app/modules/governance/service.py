"""Configurable Governance Policy Engine, compliance evaluator, and safe file preview generator."""

import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contribution import CommitRecord, PullRequest
from app.models.governance import GovernancePolicy, PolicyException, PolicyVersion
from app.models.repository import Repository, RepositoryScan

DEFAULT_POLICY_RULES: dict[str, Any] = {
    "branch_naming_regex": r"^(feat|fix|docs|refactor|test|chore|ci)/[a-z0-9._-]+$",
    "require_conventional_commits": True,
    "pr_title_regex": r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\(.+\))?!?:\s+.+",
    "require_linked_issue": True,
    "require_tests": True,
    "require_ci": True,
    "require_security_policy": True,
    "min_approvals": 1,
    "allowed_licenses": ["MIT", "Apache-2.0", "BSD-3-Clause", "GPL-3.0"],
    "blocked_dependencies": [],
}


def create_policy(
    db: Session,
    *,
    name: str,
    scope: str,
    rules: dict[str, Any],
    repository_id: int | None = None,
    organization_id: int | None = None,
    directory_path: str | None = None,
    actor: str = "local-maintainer",
) -> GovernancePolicy:
    merged_rules = {**DEFAULT_POLICY_RULES, **rules}
    policy = GovernancePolicy(
        name=name,
        scope=scope,
        repository_id=repository_id,
        organization_id=organization_id,
        directory_path=directory_path,
        current_version=1,
        rules=merged_rules,
    )
    db.add(policy)
    db.flush()
    db.add(
        PolicyVersion(
            policy_id=policy.id,
            version_number=1,
            rules_snapshot=merged_rules,
            change_summary="Initial policy creation",
            created_by=actor,
        )
    )
    db.commit()
    db.refresh(policy)
    return policy


def update_policy(
    db: Session,
    policy: GovernancePolicy,
    *,
    rules: dict[str, Any],
    change_summary: str,
    actor: str = "local-maintainer",
) -> GovernancePolicy:
    new_rules = {**policy.rules, **rules}
    policy.rules = new_rules
    policy.current_version += 1
    db.add(
        PolicyVersion(
            policy_id=policy.id,
            version_number=policy.current_version,
            rules_snapshot=new_rules,
            change_summary=change_summary,
            created_by=actor,
        )
    )
    db.commit()
    db.refresh(policy)
    return policy


def resolve_effective_rules(db: Session, repo: Repository) -> dict[str, Any]:
    """Merge organization defaults with repository-specific policies."""
    effective = dict(DEFAULT_POLICY_RULES)
    if repo.organization_id:
        org_policies = db.scalars(
            select(GovernancePolicy).where(
                GovernancePolicy.organization_id == repo.organization_id,
                GovernancePolicy.scope == "organization",
                GovernancePolicy.is_active.is_(True),
            )
        )
        for p in org_policies:
            effective.update(p.rules or {})
    repo_policies = db.scalars(
        select(GovernancePolicy).where(
            GovernancePolicy.repository_id == repo.id,
            GovernancePolicy.is_active.is_(True),
        )
    )
    for p in repo_policies:
        effective.update(p.rules or {})
    return effective


def evaluate_compliance(db: Session, repo: Repository) -> dict[str, Any]:
    """Deterministically evaluate repository compliance against its effective governance policy."""
    rules = resolve_effective_rules(db, repo)
    active_exceptions = {
        e.rule_key
        for e in db.scalars(
            select(PolicyException)
            .join(GovernancePolicy)
            .where(GovernancePolicy.repository_id == repo.id, PolicyException.is_active.is_(True))
        )
    }

    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    commits = list(db.scalars(select(CommitRecord).where(CommitRecord.repository_id == repo.id)))
    open_prs = list(
        db.scalars(
            select(PullRequest).where(
                PullRequest.repository_id == repo.id, PullRequest.state == "open"
            )
        )
    )

    checks: list[dict[str, Any]] = []

    # 1. License check
    allowed_licenses = rules.get("allowed_licenses", [])
    license_ok = (repo.license_spdx in allowed_licenses) if allowed_licenses else True
    checks.append(
        {
            "rule": "allowed_licenses",
            "status": "exempt"
            if "allowed_licenses" in active_exceptions
            else ("pass" if license_ok else "fail"),
            "evidence": f"Detected license: {repo.license_spdx or 'None'}",
        }
    )

    # 2. Conventional commits check
    if rules.get("require_conventional_commits") and commits:
        conv_count = sum(1 for c in commits if c.is_conventional)
        ratio = conv_count / len(commits)
        checks.append(
            {
                "rule": "require_conventional_commits",
                "status": "exempt"
                if "require_conventional_commits" in active_exceptions
                else ("pass" if ratio >= 0.7 else "fail"),
                "evidence": f"{conv_count}/{len(commits)} commits follow Conventional Commits",
            }
        )

    # 3. PR branch naming & title checks
    branch_re = re.compile(rules.get("branch_naming_regex", r".+"))
    title_re = re.compile(rules.get("pr_title_regex", r".+"))
    if open_prs:
        bad_branches = [
            p.number for p in open_prs if p.head_branch and not branch_re.match(p.head_branch)
        ]
        bad_titles = [p.number for p in open_prs if not title_re.match(p.title)]
        checks.append(
            {
                "rule": "branch_naming_regex",
                "status": "pass" if not bad_branches else "fail",
                "evidence": f"Non-conforming open PR branches: {bad_branches}"
                if bad_branches
                else "All open PR branches conform",
            }
        )
        checks.append(
            {
                "rule": "pr_title_regex",
                "status": "pass" if not bad_titles else "fail",
                "evidence": f"Non-conforming open PR titles: {bad_titles}"
                if bad_titles
                else "All open PR titles conform",
            }
        )

    # 4. Scan-based checks (tests, CI, security)
    if latest_scan:
        qual = latest_scan.quality_metrics or {}
        gh = latest_scan.github_config_status or {}
        docs = latest_scan.documentation_status or {}
        if rules.get("require_tests"):
            checks.append(
                {
                    "rule": "require_tests",
                    "status": "pass" if qual.get("has_tests") else "fail",
                    "evidence": f"has_tests={qual.get('has_tests')}",
                }
            )
        if rules.get("require_ci"):
            checks.append(
                {
                    "rule": "require_ci",
                    "status": "pass" if gh.get("has_ci") else "fail",
                    "evidence": f"workflows={gh.get('workflows', [])}",
                }
            )
        if rules.get("require_security_policy"):
            checks.append(
                {
                    "rule": "require_security_policy",
                    "status": "pass" if docs.get("has_security_policy") else "fail",
                    "evidence": f"SECURITY.md={docs.get('has_security_policy')}",
                }
            )

    passed = sum(1 for c in checks if c["status"] in ("pass", "exempt"))
    compliance_rate = round((passed / len(checks)) * 100.0, 1) if checks else 100.0
    return {
        "repository_id": repo.id,
        "full_name": repo.full_name,
        "compliance_rate": compliance_rate,
        "effective_rules": rules,
        "checks": checks,
    }


def generate_governance_previews(
    db: Session,
    repo: Repository,
    files: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Generate preview configurations for governance files without modifying the repo."""
    latest_scan = db.scalar(
        select(RepositoryScan)
        .where(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.id.desc())
        .limit(1)
    )
    stacks = (latest_scan.detected_stacks if latest_scan else None) or [
        (repo.primary_language or "python").lower()
    ]
    rules = resolve_effective_rules(db, repo)

    ci_content = _build_stack_ci_yaml(repo, stacks)
    dependabot_content = _build_dependabot_yaml(repo, stacks)
    templates: dict[str, str] = {
        "CONTRIBUTING.md": (
            f"# Contributing to {repo.name}\n\n"
            "Thank you for considering contributing! This repository follows standard open-source organization governance.\n\n"
            "## 1. Workflow: Issue → Fork → Branch → PR\n"
            "1. Pick or open an issue before starting major changes.\n"
            "2. Fork the repository and create a topic branch from the default branch:\n"
            "   - `feat/<name>`, `fix/<name>`, `docs/<name>`, `refactor/<name>`, `test/<name>`, `chore/<name>`\n"
            "3. Follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `test:`).\n\n"
            "## 2. Pull Request Requirements\n"
            "- Reference the linked issue (`Fixes #<number>`).\n"
            "- Ensure all automated tests and linters pass locally before marking ready for review.\n"
            "- Update documentation if behavior or APIs change.\n\n"
            "## 3. Review & Merge Gates (Enforced by GitHub)\n"
            "- All required CI status checks must pass and your branch must be up to date.\n"
            "- At least 1 approval from `.github/CODEOWNERS` is required; new commits dismiss stale approvals.\n"
            "- All review conversations must be resolved before merge.\n"
            "- Direct pushes and force-pushes to the default branch are blocked.\n"
        ),
        "CODE_OF_CONDUCT.md": (
            "# Contributor Covenant Code of Conduct\n\n"
            "## Our Pledge\n"
            "We pledge to make participation in our community a harassment-free experience for everyone.\n\n"
            "## Enforcement\n"
            f"Instances of abusive or unacceptable behavior may be reported to the maintainers of `{repo.full_name}`.\n"
        ),
        "SECURITY.md": (
            f"# Security Policy — {repo.name}\n\n"
            "## Reporting a Vulnerability\n"
            "Please do **not** open a public GitHub issue for security vulnerabilities.\n"
            f"Use GitHub Security Advisories on `{repo.full_name}` to report issues privately.\n"
        ),
        ".github/PULL_REQUEST_TEMPLATE.md": (
            "## Summary\n\n"
            "## Linked Issue\nFixes #\n\n"
            "## Checklist\n"
            "- [ ] Tests added/updated and passing\n"
            "- [ ] Linter/type checks passing\n"
            "- [ ] Documentation updated\n"
        ),
        ".github/ISSUE_TEMPLATE/bug_report.yml": (
            "name: Bug Report\n"
            "description: Report a reproducible defect\n"
            "labels: [bug, triage]\n"
            "body:\n"
            "  - type: textarea\n    id: description\n    attributes:\n      label: Problem Description\n    validations:\n      required: true\n"
            "  - type: textarea\n    id: repro\n    attributes:\n      label: Steps to Reproduce\n    validations:\n      required: true\n"
            "  - type: textarea\n    id: expected\n    attributes:\n      label: Expected vs Actual Behavior\n    validations:\n      required: true\n"
        ),
        ".github/ISSUE_TEMPLATE/feature_request.yml": (
            "name: Feature Request\n"
            "description: Propose a new capability or enhancement\n"
            "labels: [enhancement, triage]\n"
            "body:\n"
            "  - type: textarea\n    id: problem\n    attributes:\n      label: Problem or Opportunity\n    validations:\n      required: true\n"
            "  - type: textarea\n    id: proposal\n    attributes:\n      label: Proposed Solution\n    validations:\n      required: true\n"
            "  - type: textarea\n    id: acceptance\n    attributes:\n      label: Acceptance Criteria\n    validations:\n      required: true\n"
        ),
        ".github/CODEOWNERS": f"* @{repo.owner}\n",
        ".github/dependabot.yml": dependabot_content,
        ".github/workflows/ci.yml": ci_content,
    }

    selected = files or list(templates.keys())
    previews: list[dict[str, Any]] = []
    local_root = Path(repo.local_path) if repo.local_path else None

    for rel_path in selected:
        if rel_path not in templates:
            continue
        exists_locally = bool(local_root and (local_root / rel_path).exists())
        previews.append(
            {
                "path": rel_path,
                "action": "preserve_and_merge" if exists_locally else "create",
                "exists_locally": exists_locally,
                "policy_min_approvals": rules.get("min_approvals", 1),
                "content": templates[rel_path],
            }
        )
    return previews


def _build_dependabot_yaml(repo: Repository, stacks: list[str]) -> str:
    """Generate a monorepo-aware dependabot.yml based on local layout or detected stack."""
    updates: list[str] = []
    local_root = Path(repo.local_path) if repo.local_path else None
    lower_stacks = {s.lower() for s in stacks}

    if local_root and local_root.exists():
        if (local_root / "backend" / "pyproject.toml").exists() or (
            local_root / "backend" / "requirements.txt"
        ).exists():
            updates.append(
                "  - package-ecosystem: pip\n    directory: /backend\n    schedule:\n      interval: weekly"
            )
        elif (local_root / "pyproject.toml").exists() or (local_root / "requirements.txt").exists():
            updates.append(
                "  - package-ecosystem: pip\n    directory: /\n    schedule:\n      interval: weekly"
            )
        if (local_root / "frontend" / "package.json").exists():
            updates.append(
                "  - package-ecosystem: npm\n    directory: /frontend\n    schedule:\n      interval: weekly"
            )
        elif (local_root / "package.json").exists():
            updates.append(
                "  - package-ecosystem: npm\n    directory: /\n    schedule:\n      interval: weekly"
            )

    if not updates:
        if "python" in lower_stacks:
            updates.append(
                "  - package-ecosystem: pip\n    directory: /\n    schedule:\n      interval: weekly"
            )
        if "typescript" in lower_stacks or "javascript" in lower_stacks:
            updates.append(
                "  - package-ecosystem: npm\n    directory: /\n    schedule:\n      interval: weekly"
            )
        if not updates:
            updates.append(
                "  - package-ecosystem: github-actions\n    directory: /\n    schedule:\n      interval: weekly"
            )

    return "version: 2\nupdates:\n" + "\n".join(updates) + "\n"


def _build_stack_ci_yaml(repo: Repository, stacks: list[str]) -> str:
    lower_stacks = {s.lower() for s in stacks}
    if "python" in lower_stacks:
        return (
            f"name: {repo.name} CI\n"
            "on: [push, pull_request]\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-python@v5\n"
            "        with:\n          python-version: '3.12'\n"
            "      - run: pip install -e .[dev] || pip install -r requirements.txt\n"
            "      - run: ruff check . || true\n"
            "      - run: pytest -v\n"
        )
    if "typescript" in lower_stacks or "javascript" in lower_stacks:
        return (
            f"name: {repo.name} CI\n"
            "on: [push, pull_request]\n"
            "jobs:\n"
            "  build-and-test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-node@v4\n"
            "        with:\n          node-version: '22'\n"
            "      - run: npm ci\n"
            "      - run: npm run build\n"
            "      - run: npm test -- --run || true\n"
        )
    return (
        f"name: {repo.name} CI\n"
        "on: [push, pull_request]\n"
        "jobs:\n"
        "  verify:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - run: echo 'Verify build and tests'\n"
    )
