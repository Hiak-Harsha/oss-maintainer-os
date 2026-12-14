"""Phase 10 upgrade tests: background scheduler, approved GitHub bot PR apply, and AST analyzer."""

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import TokenVault
from app.integrations.github_bot import (
    apply_governance_pr,
    post_pr_advisory_comment,
    protect_default_branch,
)
from app.integrations.github_client import GitHubClient
from app.models.contribution import PullRequest
from app.models.repository import Repository
from app.modules.intelligence.deep_analyzer import analyze_local_python_quality
from app.modules.scheduler.worker import run_reconciliation_cycle


def test_deep_ast_analyzer_detects_unsafe_and_bare_except(tmp_path: Path) -> None:
    sample = tmp_path / "app.py"
    sample.write_text(
        "def risky(x):\n"
        "    try:\n"
        "        return eval(x)\n"
        "    except:\n"
        "        return None\n",
        encoding="utf-8",
    )
    report = analyze_local_python_quality(tmp_path)
    assert report["python_files_analyzed"] == 1
    assert report["bare_excepts_count"] == 1
    assert len(report["unsafe_calls"]) == 1
    assert report["unsafe_calls"][0]["call"] == "eval"


@pytest.mark.asyncio
async def test_approved_github_bot_draft_pr_and_comment(db_session: Session) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="bot-demo",
        full_name="Hiak-Harsha/bot-demo",
        html_url="https://github.com/Hiak-Harsha/bot-demo",
        primary_language="Python",
    )
    db_session.add(repo)
    db_session.flush()
    pr = PullRequest(
        repository_id=repo.id,
        number=15,
        title="feat: sample",
        state="open",
        head_branch="feat/sample",
        base_branch="main",
        html_url="https://github.com/Hiak-Harsha/bot-demo/pull/15",
        readiness_status="ready_for_human_review",
        risk_score=0.0,
    )
    db_session.add(pr)
    db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p.endswith("/git/ref/heads/main"):
            return httpx.Response(200, json={"object": {"sha": "deadbeef"}})
        if p.endswith("/git/refs"):
            return httpx.Response(201, json={"ref": "refs/heads/chore/ossm-governance-pack"})
        if "/contents/" in p and request.method == "GET":
            return httpx.Response(404, json={"message": "Not Found"})
        if "/contents/" in p and request.method == "PUT":
            return httpx.Response(201, json={"content": {"path": p}})
        if p.endswith("/pulls") and request.method == "POST":
            return httpx.Response(
                201,
                json={"number": 88, "html_url": "https://github.com/Hiak-Harsha/bot-demo/pull/88"},
            )
        if p.endswith("/issues/15/comments") and request.method == "POST":
            return httpx.Response(
                201,
                json={"html_url": "https://github.com/Hiak-Harsha/bot-demo/pull/15#issuecomment-1"},
            )
        if p.endswith("/branches/main/protection") and request.method == "PUT":
            return httpx.Response(200, json={"url": "https://api.github.com/repos/Hiak-Harsha/bot-demo/branches/main/protection"})
        return httpx.Response(404, json={})

    gh_client = GitHubClient(token="test", transport=httpx.MockTransport(handler))
    res = await apply_governance_pr(
        db_session,
        repo,
        client=gh_client,
        approved=True,
        files=["CONTRIBUTING.md", "SECURITY.md"],
    )
    assert res["status"] == "draft_pr_created"
    assert res["pr_number"] == 88
    assert len(res["files_committed"]) == 2

    comment_res = await post_pr_advisory_comment(
        db_session, repo, pr, client=gh_client, approved=True
    )
    assert comment_res["status"] == "comment_posted"

    bp_res = await protect_default_branch(db_session, repo, client=gh_client, approved=True)
    assert bp_res["status"] == "branch_protected"
    assert bp_res["enforce_admins"] is False


@pytest.mark.asyncio
async def test_scheduler_status_and_cycle(client: TestClient, db_session: Session) -> None:
    status_res = client.get("/api/v1/scheduler/status")
    assert status_res.status_code == 200
    assert "runs_count" in status_res.json()

    settings = get_settings()
    vault = TokenVault(settings.encryption_key)
    summary = await run_reconciliation_cycle(db_session, settings, vault)
    assert summary["errors"] == 0
