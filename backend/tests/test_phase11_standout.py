"""Phase 11 tests: monorepo dependabot, Check Runs, webhook auto-triage, PR reviews GET, GFI drafter."""

import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.github_bot import publish_pr_check_run
from app.integrations.github_client import GitHubClient
from app.models.contribution import Issue, PullRequest
from app.models.repository import Repository, RepositoryScan
from app.modules.governance.service import generate_governance_previews


def test_monorepo_dependabot_and_feature_template_preview(tmp_path: Path, db_session: Session) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package.json").write_text('{"name":"ui"}\n', encoding="utf-8")

    repo = Repository(
        owner="Hiak-Harsha",
        name="mono-demo",
        full_name="Hiak-Harsha/mono-demo",
        html_url="https://github.com/Hiak-Harsha/mono-demo",
        local_path=str(tmp_path),
    )
    db_session.add(repo)
    db_session.commit()

    previews = generate_governance_previews(
        db_session,
        repo,
        files=[".github/dependabot.yml", ".github/ISSUE_TEMPLATE/feature_request.yml"],
    )
    dep = next(p for p in previews if p["path"] == ".github/dependabot.yml")
    assert "directory: /backend" in dep["content"]
    assert "directory: /frontend" in dep["content"]
    assert "package-ecosystem: npm" in dep["content"]
    assert any(p["path"] == ".github/ISSUE_TEMPLATE/feature_request.yml" for p in previews)


@pytest.mark.asyncio
async def test_publish_check_run_and_list_pr_reviews(client: TestClient, db_session: Session) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="chk-demo",
        full_name="Hiak-Harsha/chk-demo",
        html_url="https://github.com/Hiak-Harsha/chk-demo",
    )
    db_session.add(repo)
    db_session.flush()
    pr = PullRequest(
        repository_id=repo.id,
        number=7,
        title="feat: check run",
        state="open",
        head_branch="feat/check-run",
        base_branch="main",
        html_url="https://github.com/Hiak-Harsha/chk-demo/pull/7",
        readiness_status="ready_for_human_review",
        risk_score=0.0,
    )
    db_session.add(pr)
    db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/check-runs"):
            return httpx.Response(
                201,
                json={"id": 555, "html_url": "https://github.com/Hiak-Harsha/chk-demo/runs/555"},
            )
        return httpx.Response(404, json={})

    gh_client = GitHubClient(token="test", transport=httpx.MockTransport(handler))
    res = await publish_pr_check_run(
        db_session,
        repo,
        pr,
        client=gh_client,
        approved=True,
        head_sha="abc1234567",
    )
    assert res["status"] == "check_run_published"
    assert res["conclusion"] == "success"

    post_rev = client.post(
        f"/api/v1/pull-requests/{pr.id}/reviews",
        json={"reviewer_login": "Hiak-Harsha", "review_state": "approved", "summary": "Looks good"},
    )
    assert post_rev.status_code == 201
    reviews = client.get(f"/api/v1/pull-requests/{pr.id}/reviews")
    assert reviews.status_code == 200
    assert len(reviews.json()) == 1


def test_webhook_auto_triage_and_gfi_drafter(client: TestClient, db_session: Session, monkeypatch) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="triage-demo",
        full_name="Hiak-Harsha/triage-demo",
        html_url="https://github.com/Hiak-Harsha/triage-demo",
        primary_language="Python",
    )
    db_session.add(repo)
    db_session.flush()
    db_session.add(
        RepositoryScan(
            repository_id=repo.id,
            detected_stacks=["python"],
            documentation_status={"has_troubleshooting": False},
            quality_metrics={"has_tests": False, "ast_analysis": {"missing_public_docstrings": 4, "bare_excepts_count": 2}},
            health_score=50.0,
        )
    )
    db_session.commit()

    settings = get_settings()
    monkeypatch.setattr(settings, "github_webhook_secret", "triage-secret")

    # Issue webhook auto-classifies into DB
    issue_payload = json.dumps(
        {
            "action": "opened",
            "repository": {"full_name": "Hiak-Harsha/triage-demo"},
            "issue": {"id": 801, "number": 12, "title": "Fix typo in docs README", "body": "Small typo fix.", "user": {"login": "dev1"}},
        }
    ).encode("utf-8")
    sig_issue = "sha256=" + hmac.new(b"triage-secret", issue_payload, hashlib.sha256).hexdigest()
    res_i = client.post(
        "/api/v1/webhooks/github",
        content=issue_payload,
        headers={"X-GitHub-Event": "issues", "X-GitHub-Delivery": "triage-iss-1", "X-Hub-Signature-256": sig_issue},
    )
    assert res_i.status_code == 200
    saved_issue = db_session.scalar(select(Issue).where(Issue.repository_id == repo.id, Issue.number == 12))
    assert saved_issue is not None
    assert saved_issue.category == "docs"
    assert saved_issue.difficulty == "beginner"

    # Good-first-issue drafter returns concrete proposals
    drafts = client.get(f"/api/v1/repositories/{repo.id}/good-first-issue-drafts")
    assert drafts.status_code == 200
    assert len(drafts.json()) >= 3
