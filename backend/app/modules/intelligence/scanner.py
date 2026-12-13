"""Repository Intelligence Scanner: inspects local workspace or GitHub contents."""

import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.repository import Repository, RepositoryScan, SecurityFinding
from app.modules.intelligence.deep_analyzer import analyze_local_python_quality

logger = logging.getLogger(__name__)


def _read_local_inventory(local_path: Path) -> tuple[set[str], dict[str, str]]:
    """Collect relative file paths and key governance/config file contents from local disk."""
    rel_paths: set[str] = set()
    contents: dict[str, str] = {}
    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}

    for item in local_path.rglob("*"):
        parts = set(item.relative_to(local_path).parts)
        if parts & skip_dirs:
            continue
        if item.is_file():
            rel = item.relative_to(local_path).as_posix()
            rel_paths.add(rel)
            lower = rel.lower()
            if lower in {
                "readme.md",
                "contributing.md",
                "code_of_conduct.md",
                "security.md",
                "license",
                "license.md",
                "pyproject.toml",
                "package.json",
                ".env.example",
                "codeowners",
                ".github/codeowners",
                ".github/pull_request_template.md",
            } or lower.startswith(".github/workflows/"):
                try:
                    contents[rel] = item.read_text(encoding="utf-8", errors="replace")[:15000]
                except OSError:
                    pass
    return rel_paths, contents


async def _read_github_inventory(
    client: GitHubClient, owner: str, name: str
) -> tuple[set[str], dict[str, str]]:
    """Collect top-level and .github file paths + key docs from GitHub API."""
    rel_paths: set[str] = set()
    contents: dict[str, str] = {}
    try:
        root_items = await client.get_contents(owner, name, "")
    except GitHubAPIError:
        return rel_paths, contents

    if isinstance(root_items, list):
        for entry in root_items:
            p = entry.get("path", "")
            if p:
                rel_paths.add(p)

    for sub in (".github", ".github/workflows", ".github/ISSUE_TEMPLATE", "tests", "docs"):
        try:
            sub_items = await client.get_contents(owner, name, sub)
            if isinstance(sub_items, list):
                for entry in sub_items:
                    p = entry.get("path", "")
                    if p:
                        rel_paths.add(p)
        except GitHubAPIError:
            continue

    for doc_name in (
        "README.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "pyproject.toml",
        "package.json",
    ):
        if doc_name in rel_paths or doc_name.lower() in {p.lower() for p in rel_paths}:
            text = await client.get_file_text(owner, name, doc_name)
            if text is not None:
                contents[doc_name] = text[:15000]
    return rel_paths, contents


def _detect_stacks(rel_paths: set[str], contents: dict[str, str]) -> list[str]:
    lower_paths = {p.lower() for p in rel_paths}
    stacks: list[str] = []
    if any(
        p.endswith(".py") or p.endswith("pyproject.toml") or p.endswith("requirements.txt")
        for p in lower_paths
    ):
        stacks.append("python")
    if "package.json" in lower_paths or any(p.endswith((".ts", ".tsx")) for p in lower_paths):
        stacks.append(
            "typescript" if any(p.endswith((".ts", ".tsx")) for p in lower_paths) else "javascript"
        )
    if any(p.endswith(".ps1") for p in lower_paths):
        stacks.append("powershell")
    if any("dockerfile" in p or "docker-compose" in p for p in lower_paths):
        stacks.append("docker")
    if "cmakelists.txt" in lower_paths or any(
        p.endswith((".cpp", ".c", ".h")) for p in lower_paths
    ):
        stacks.append("cpp")
    if any(p.endswith(".kt") or "build.gradle" in p for p in lower_paths):
        stacks.append("kotlin")
    if not stacks:
        stacks.append("unknown")
    return stacks


def _find_by_lower(rel_paths: set[str], target: str) -> str | None:
    target_l = target.lower()
    for p in rel_paths:
        if p.lower() == target_l:
            return p
    return None


def _analyze_readme(readme_text: str) -> dict[str, bool]:
    low = readme_text.lower()
    return {
        "has_readme": bool(readme_text.strip()),
        "has_overview": len(readme_text.strip()) >= 150,
        "has_install": any(
            k in low for k in ("install", "quick start", "quickstart", "prerequisites")
        ),
        "has_setup": any(k in low for k in ("setup", ".env", "configuration", "environment")),
        "has_architecture": any(
            k in low for k in ("architecture", "system design", "modules", "overview")
        ),
        "has_usage_examples": any(k in low for k in ("usage", "example", "curl", "```")),
        "has_troubleshooting": any(k in low for k in ("troubleshoot", "faq", "known issues")),
    }


async def run_repository_scan(
    db: Session,
    repo: Repository,
    *,
    client: GitHubClient | None = None,
) -> RepositoryScan:
    """Scan a repository's structure, quality, docs, and GitHub config."""
    rel_paths: set[str] = set()
    contents: dict[str, str] = {}
    scan_source = "github"

    if repo.local_path and Path(repo.local_path).exists():
        rel_paths, contents = _read_local_inventory(Path(repo.local_path))
        scan_source = "local"

    if client is not None:
        gh_paths, gh_contents = await _read_github_inventory(client, repo.owner, repo.name)
        rel_paths |= gh_paths
        for k, v in gh_contents.items():
            contents.setdefault(k, v)
        if scan_source == "local" and gh_paths:
            scan_source = "local_and_github"

    stacks = _detect_stacks(rel_paths, contents)
    lower_paths = {p.lower() for p in rel_paths}

    readme_key = next((k for k in contents if k.lower() == "readme.md"), None)
    readme_text = contents.get(readme_key, "") if readme_key else ""
    docs_status = _analyze_readme(readme_text)
    docs_status["has_license"] = any(p.startswith("license") for p in lower_paths) or bool(
        repo.license_spdx
    )
    docs_status["has_contributing"] = any("contributing" in p for p in lower_paths)
    docs_status["has_code_of_conduct"] = any("code_of_conduct" in p for p in lower_paths)
    docs_status["has_security_policy"] = any(
        p == "security.md" or p.endswith("/security.md") for p in lower_paths
    )
    docs_status["has_docs_dir"] = any(p.startswith("docs/") for p in lower_paths)
    docs_status["has_env_example"] = ".env.example" in lower_paths

    workflows = sorted(
        p
        for p in rel_paths
        if p.lower().startswith(".github/workflows/") and p.lower().endswith((".yml", ".yaml"))
    )
    issue_templates = sorted(p for p in rel_paths if p.lower().startswith(".github/issue_template"))
    has_pr_template = any("pull_request_template" in p for p in lower_paths)
    has_codeowners = any(p.endswith("codeowners") for p in lower_paths)
    has_dependabot = any("dependabot" in p for p in lower_paths)

    branch_protection = None
    if client is not None:
        try:
            branch_protection = await client.get_branch_protection(
                repo.owner, repo.name, repo.default_branch
            )
        except GitHubAPIError:
            branch_protection = None

    github_config_status: dict[str, Any] = {
        "workflows": workflows,
        "has_ci": len(workflows) > 0,
        "issue_templates": issue_templates,
        "has_issue_templates": len(issue_templates) > 0,
        "has_pr_template": has_pr_template,
        "has_codeowners": has_codeowners,
        "has_dependabot": has_dependabot,
        "branch_protection_enabled": branch_protection is not None,
    }

    has_tests = any("test" in p for p in lower_paths)
    pyproject_text = contents.get(_find_by_lower(set(contents.keys()), "pyproject.toml") or "", "")
    package_text = contents.get(_find_by_lower(set(contents.keys()), "package.json") or "", "")
    has_linter = (
        "ruff" in pyproject_text.lower()
        or "eslint" in package_text.lower()
        or ".oxlintrc.json" in lower_paths
        or any(
            "ruff" in contents.get(w, "").lower() or "eslint" in contents.get(w, "").lower()
            for w in workflows
        )
    )
    has_typecheck = (
        "mypy" in pyproject_text.lower()
        or "tsconfig" in " ".join(lower_paths)
        or "tsc" in package_text.lower()
    )

    quality_metrics: dict[str, Any] = {
        "total_files_indexed": len(rel_paths),
        "has_tests": has_tests,
        "has_linter": has_linter,
        "has_typecheck": has_typecheck,
        "has_gitignore": ".gitignore" in lower_paths,
    }
    if repo.local_path and Path(repo.local_path).exists() and "python" in stacks:
        ast_report = analyze_local_python_quality(Path(repo.local_path))
        quality_metrics["ast_analysis"] = ast_report
        for unsafe in ast_report.get("unsafe_calls", [])[:5]:
            db.add(
                SecurityFinding(
                    repository_id=repo.id,
                    source="ast_deep_analyzer",
                    severity="high",
                    title=f"Unsafe call {unsafe['call']}",
                    description=f"Static AST scan detected {unsafe['call']} in {unsafe['file']}:{unsafe['line']}.",
                    file_path=unsafe["file"],
                    line_number=unsafe["line"],
                    remediation="Replace dynamic execution or shell=True with safe parameterized APIs.",
                )
            )

    structure_summary = {
        "top_level_entries": sorted({p.split("/")[0] for p in rel_paths})[:30],
        "has_modular_dirs": any(
            d in " ".join(lower_paths)
            for d in ("src/", "app/", "backend/", "frontend/", "modules/")
        ),
    }

    findings: list[dict[str, Any]] = []
    if not docs_status["has_contributing"]:
        findings.append(
            {
                "category": "governance",
                "severity": "medium",
                "title": "Missing CONTRIBUTING.md",
                "evidence": "No CONTRIBUTING.md found in repository root.",
            }
        )
    if not docs_status["has_security_policy"]:
        findings.append(
            {
                "category": "security",
                "severity": "medium",
                "title": "Missing SECURITY.md",
                "evidence": "No SECURITY.md vulnerability disclosure policy found.",
            }
        )
    if not docs_status["has_code_of_conduct"]:
        findings.append(
            {
                "category": "community",
                "severity": "low",
                "title": "Missing CODE_OF_CONDUCT.md",
                "evidence": "No CODE_OF_CONDUCT.md found.",
            }
        )
    if not github_config_status["has_pr_template"]:
        findings.append(
            {
                "category": "workflow",
                "severity": "medium",
                "title": "Missing Pull Request Template",
                "evidence": "No .github/PULL_REQUEST_TEMPLATE.md found.",
            }
        )
    if not has_tests:
        findings.append(
            {
                "category": "quality",
                "severity": "high",
                "title": "No test suite detected",
                "evidence": "No test files or tests/ directory detected.",
            }
        )
    if not github_config_status["has_ci"]:
        findings.append(
            {
                "category": "ci",
                "severity": "high",
                "title": "No GitHub Actions CI workflow",
                "evidence": "No .github/workflows/*.yml detected.",
            }
        )

    # Sync security findings if missing critical security hygiene
    existing_sec = db.scalars(
        select(SecurityFinding).where(SecurityFinding.repository_id == repo.id)
    ).all()
    if not docs_status["has_security_policy"] and not any(
        f.title == "Missing SECURITY.md" for f in existing_sec
    ):
        db.add(
            SecurityFinding(
                repository_id=repo.id,
                source="deterministic_scanner",
                severity="medium",
                title="Missing SECURITY.md",
                description="Repository does not define a security vulnerability reporting policy.",
                remediation="Add SECURITY.md with supported versions and private reporting instructions.",
            )
        )

    score_components = [
        15
        if docs_status["has_readme"] and docs_status["has_install"]
        else 5
        if docs_status["has_readme"]
        else 0,
        10 if docs_status["has_license"] else 0,
        10 if docs_status["has_contributing"] else 0,
        10 if docs_status["has_security_policy"] else 0,
        15 if has_tests else 0,
        15 if github_config_status["has_ci"] else 0,
        10 if has_linter else 0,
        5 if has_typecheck else 0,
        5 if github_config_status["has_issue_templates"] else 0,
        5 if github_config_status["has_pr_template"] else 0,
    ]
    health_score = float(sum(score_components))

    scan = RepositoryScan(
        repository_id=repo.id,
        scan_source=scan_source,
        detected_stacks=stacks,
        structure_summary=structure_summary,
        quality_metrics=quality_metrics,
        documentation_status=docs_status,
        github_config_status=github_config_status,
        findings=findings,
        health_score=health_score,
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return scan
