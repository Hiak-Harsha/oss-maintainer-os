"""Phase 9 & Ecosystem verification tests: Workflows with approval checkpoints & Ecosystem APIs."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.repository import Repository


def test_workflow_approval_checkpoint_and_ecosystem_apis(
    client: TestClient, db_session: Session
) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="wf-demo",
        full_name="Hiak-Harsha/wf-demo",
        html_url="https://github.com/Hiak-Harsha/wf-demo",
        primary_language="Python",
    )
    db_session.add(repo)
    db_session.commit()

    workflows = client.get("/api/v1/workflows").json()
    assert len(workflows) >= 2
    wf_id = workflows[0]["id"]

    exec_res = client.post(
        f"/api/v1/workflows/{wf_id}/trigger",
        json={"repository_id": repo.id, "trigger_payload": {"reason": "scheduled"}},
    )
    assert exec_res.status_code == 200
    exec_data = exec_res.json()
    assert exec_data["status"] == "awaiting_approval"

    # Unapproved execute must fail with 403
    denied = client.post(
        f"/api/v1/workflow-executions/{exec_data['id']}/approve",
        json={"approved": False},
    )
    assert denied.status_code == 403

    # Approved execute completes workflow
    approved = client.post(
        f"/api/v1/workflow-executions/{exec_data['id']}/approve",
        json={"approved": True},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "completed"

    eco_readiness = client.get("/api/v1/ecosystem/readiness")
    assert eco_readiness.status_code == 200
    assert eco_readiness.json()[0]["repository"] == "Hiak-Harsha/wf-demo"
