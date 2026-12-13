"""Phase 5 verification tests: PR analysis, deterministic vs AI findings, and review workflow."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.contribution import PullRequest
from app.models.repository import Repository
from app.modules.pull_requests.service import analyze_pull_request


@pytest.mark.asyncio
async def test_pr_analysis_separates_deterministic_findings(
    client: TestClient, db_session: Session
) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="pr-demo",
        full_name="Hiak-Harsha/pr-demo",
        html_url="https://github.com/Hiak-Harsha/pr-demo",
        primary_language="Python",
    )
    db_session.add(repo)
    db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        number=42,
        title="Update auth module",
        body="Quick update",
        state="open",
        head_branch="patch-1",
        base_branch="main",
        html_url="https://github.com/Hiak-Harsha/pr-demo/pull/42",
    )
    db_session.add(pr)
    db_session.commit()
    db_session.refresh(pr)

    analyzed = await analyze_pull_request(
        db_session,
        repo,
        pr,
        files_override=[
            {
                "filename": "app/auth.py",
                "additions": 20,
                "deletions": 5,
                "patch": "+eval(user_input)",
            },
        ],
    )
    assert analyzed.readiness_status == "potentially_risky"
    assert analyzed.risk_score >= 35.0
    assert any(
        f["type"] == "deterministic" and f["severity"] == "critical"
        for f in analyzed.deterministic_findings
    )
    assert any("test" in f["problem"].lower() for f in analyzed.deterministic_findings)

    rev = client.post(
        f"/api/v1/pull-requests/{pr.id}/reviews",
        json={
            "reviewer_login": "Hiak-Harsha",
            "review_state": "changes_requested",
            "summary": "Remove eval() and add unit tests.",
            "checklist_results": {"tests_added": False, "security_ok": False},
        },
    )
    assert rev.status_code == 201
    assert rev.json()["review_state"] == "changes_requested"
