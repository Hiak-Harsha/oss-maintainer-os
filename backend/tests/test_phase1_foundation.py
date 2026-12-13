"""Phase 1 verification tests: security, registry, GitHub sync, and API."""

import hashlib
import hmac
import json

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.core.security import (
    ActionLevel,
    TokenVault,
    require_action_permission,
    verify_github_signature,
)
from app.integrations.github_client import GitHubClient
from app.modules.registry.service import register_repository, sync_repository
from app.schemas.common import RepositoryRegister


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"] == "OSS Maintainer OS"


def test_token_vault_and_secret_redaction() -> None:
    key = Fernet.generate_key().decode("utf-8")
    vault = TokenVault(key)
    secret_token = "ghp_1234567890abcdef1234567890abcdef"
    encrypted = vault.encrypt(secret_token)
    assert encrypted != secret_token
    assert vault.decrypt(encrypted) == secret_token

    redacted = redact_secrets(f"Using token {secret_token} for auth")
    assert secret_token not in redacted
    assert "[REDACTED]" in redacted


def test_permission_levels_and_webhook_signature() -> None:
    require_action_permission(ActionLevel.OBSERVE, approved=False)
    require_action_permission(ActionLevel.PREPARE, approved=False)
    with pytest.raises(HTTPException) as exc:
        require_action_permission(ActionLevel.EXECUTE, approved=False)
    assert exc.value.status_code == 403
    require_action_permission(ActionLevel.EXECUTE, approved=True)

    payload = b'{"action":"opened"}'
    secret = "super-secret"
    sig = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    assert verify_github_signature(payload, sig, secret) is True
    assert verify_github_signature(payload, "sha256=bad", secret) is False


def test_connection_never_exposes_token(client: TestClient) -> None:
    res = client.post(
        "/api/v1/connections",
        json={
            "account_login": "Hiak-Harsha",
            "account_type": "user",
            "auth_mode": "pat",
            "token": "gho_secret_token_value_12345",
            "permission_level": "observe",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["account_login"] == "Hiak-Harsha"
    assert "token" not in data
    assert "encrypted_token" not in data


@pytest.mark.asyncio
async def test_repository_registration_and_mocked_sync(db_session: Session) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/repos/Hiak-Harsha/demo-repo":
            return httpx.Response(
                200,
                headers={"ETag": '"etag-1"'},
                json={
                    "id": 99001,
                    "html_url": "https://github.com/Hiak-Harsha/demo-repo",
                    "description": "Demo repo",
                    "language": "Python",
                    "default_branch": "main",
                    "private": False,
                    "archived": False,
                    "topics": ["python", "oss"],
                    "stargazers_count": 5,
                    "forks_count": 1,
                    "open_issues_count": 1,
                    "license": {"spdx_id": "MIT"},
                },
            )
        if path == "/repos/Hiak-Harsha/demo-repo/issues":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 1001,
                        "number": 1,
                        "title": "Add unit tests",
                        "body": "Steps to reproduce...",
                        "state": "open",
                        "user": {"login": "alice", "id": 11},
                        "labels": [{"name": "good first issue"}],
                        "html_url": "https://github.com/Hiak-Harsha/demo-repo/issues/1",
                    }
                ],
            )
        if path == "/repos/Hiak-Harsha/demo-repo/pulls":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 2001,
                        "number": 2,
                        "title": "feat: add tests",
                        "body": "Fixes #1",
                        "state": "open",
                        "draft": False,
                        "user": {"login": "bob", "id": 12},
                        "head": {"ref": "feat/add-tests"},
                        "base": {"ref": "main"},
                        "html_url": "https://github.com/Hiak-Harsha/demo-repo/pull/2",
                    }
                ],
            )
        if path == "/repos/Hiak-Harsha/demo-repo/commits":
            return httpx.Response(
                200,
                json=[
                    {
                        "sha": "abc1234",
                        "commit": {
                            "message": "feat: initial setup",
                            "author": {"date": "2026-12-01T10:00:00Z"},
                        },
                        "author": {"login": "Hiak-Harsha"},
                    }
                ],
            )
        if path == "/repos/Hiak-Harsha/demo-repo/actions/runs":
            return httpx.Response(
                200,
                json={
                    "workflow_runs": [
                        {
                            "id": 3001,
                            "name": "CI",
                            "head_branch": "main",
                            "status": "completed",
                            "conclusion": "success",
                        }
                    ]
                },
            )
        return httpx.Response(404, json={"message": "Not Found"})

    gh_client = GitHubClient(token="test", transport=httpx.MockTransport(handler))
    repo = await register_repository(
        db_session,
        RepositoryRegister(owner="Hiak-Harsha", name="demo-repo", sync_immediately=False),
        client=gh_client,
    )
    result = await sync_repository(db_session, repo, client=gh_client)
    assert result.issues_synced == 1
    assert result.prs_synced == 1
    assert result.commits_synced == 1
    assert result.ci_runs_synced == 1
    assert repo.license_spdx == "MIT"

    # Second sync should be idempotent (commits deduplicated)
    result2 = await sync_repository(db_session, repo, client=gh_client)
    assert result2.commits_synced == 0
    assert json.loads(json.dumps(result2.model_dump()))["full_name"] == "Hiak-Harsha/demo-repo"
