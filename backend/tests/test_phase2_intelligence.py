"""Phase 2 verification tests: Repository Intelligence Scanner & 14-Criterion Readiness Auditor."""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.models.repository import Repository
from app.modules.intelligence.scanner import run_repository_scan
from app.modules.readiness.auditor import evaluate_readiness


@pytest.mark.asyncio
async def test_local_scan_and_readiness_on_sample_repo(tmp_path: Path, db_session: Session) -> None:
    # Create a minimal realistic Python repo in tmp_path
    (tmp_path / "README.md").write_text(
        "# Sample Project\n\n## Overview\nA detailed sample project for testing repository readiness.\n\n"
        "## Installation\nRun `pip install -e .`\n\n## Setup\nCopy `.env.example` to `.env`.\n",
        encoding="utf-8",
    )
    (tmp_path / "LICENSE").write_text("MIT License", encoding="utf-8")
    (tmp_path / "CONTRIBUTING.md").write_text(
        "# Contributing\nFollow ruff and pytest.", encoding="utf-8"
    )
    (tmp_path / ".env.example").write_text("API_KEY=\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[tool.ruff]\nline-length = 100\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_core.py").write_text(
        "def test_ok(): assert True\n", encoding="utf-8"
    )
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\non: [push, pull_request]\n", encoding="utf-8"
    )

    repo = Repository(
        owner="Hiak-Harsha",
        name="sample-repo",
        full_name="Hiak-Harsha/sample-repo",
        html_url="https://github.com/Hiak-Harsha/sample-repo",
        local_path=str(tmp_path),
        license_spdx="MIT",
    )
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)

    scan = await run_repository_scan(db_session, repo, client=None)
    assert "python" in scan.detected_stacks
    assert scan.quality_metrics["has_tests"] is True
    assert scan.quality_metrics["has_linter"] is True
    assert scan.github_config_status["has_ci"] is True
    assert scan.health_score >= 60.0

    assessment = evaluate_readiness(db_session, repo, scan)
    assert len(assessment.criteria_results) == 14
    assert 40.0 <= assessment.overall_score <= 95.0
    assert "Manifest" not in str(assessment.missing_policies)
    assert any("SECURITY.md" in item or "Security" in item for item in assessment.missing_policies)
    assert len(assessment.remediation_plan) > 0
