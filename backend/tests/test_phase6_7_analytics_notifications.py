"""Phase 6 & 7 verification tests: Analytics snapshots, webhook signature/replay, and notifications."""

import hashlib
import hmac
import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.repository import Repository


def test_analytics_and_webhook_dedup(client: TestClient, db_session: Session, monkeypatch) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="obs-demo",
        full_name="Hiak-Harsha/obs-demo",
        html_url="https://github.com/Hiak-Harsha/obs-demo",
    )
    db_session.add(repo)
    db_session.commit()

    overview = client.get("/api/v1/analytics/overview")
    assert overview.status_code == 200
    assert overview.json()["repositories_count"] == 1

    snap = client.get(f"/api/v1/analytics/repositories/{repo.id}?save_snapshot=true")
    assert snap.status_code == 200
    assert "project_health_score" in snap.json()

    # Test webhook HMAC verification + replay deduplication
    settings = get_settings()
    monkeypatch.setattr(settings, "github_webhook_secret", "webhook-secret-123")

    payload = json.dumps(
        {
            "action": "opened",
            "repository": {"full_name": "Hiak-Harsha/obs-demo"},
            "issue": {"number": 7, "title": "Critical security bug", "user": {"login": "eve"}},
        }
    ).encode("utf-8")
    sig = "sha256=" + hmac.new(b"webhook-secret-123", payload, hashlib.sha256).hexdigest()

    # Bad signature rejected
    bad = client.post(
        "/api/v1/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "issues",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": "sha256=bad",
        },
    )
    assert bad.status_code == 401

    # Valid signature processed
    ok = client.post(
        "/api/v1/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "issues",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": sig,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "processed"
    assert ok.json()["notification_created"] is True

    # Replay with same delivery ID ignored
    dup = client.post(
        "/api/v1/webhooks/github",
        content=payload,
        headers={
            "X-GitHub-Event": "issues",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": sig,
        },
    )
    assert dup.status_code == 200
    assert dup.json()["status"] == "duplicate_ignored"

    notifs = client.get("/api/v1/notifications?unread_only=true").json()
    assert len(notifs) == 1
    assert notifs[0]["severity"] == "critical"
