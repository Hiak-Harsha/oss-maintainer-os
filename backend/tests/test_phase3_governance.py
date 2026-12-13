"""Phase 3 verification tests: Governance policies, versioning, compliance, and file previews."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.contribution import CommitRecord
from app.models.repository import Repository


def test_policy_versioning_compliance_and_preview(client: TestClient, db_session: Session) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="gov-demo",
        full_name="Hiak-Harsha/gov-demo",
        html_url="https://github.com/Hiak-Harsha/gov-demo",
        primary_language="Python",
        license_spdx="MIT",
    )
    db_session.add(repo)
    db_session.flush()
    db_session.add(
        CommitRecord(
            repository_id=repo.id,
            sha="111aaa",
            message="feat: initial commit",
            is_conventional=True,
        )
    )
    db_session.commit()

    res = client.post(
        "/api/v1/policies",
        json={
            "name": "Python Standard Policy",
            "scope": "repository",
            "repository_id": repo.id,
            "rules": {"min_approvals": 2},
        },
    )
    assert res.status_code == 201
    policy_id = res.json()["id"]
    assert res.json()["current_version"] == 1

    patch_res = client.patch(
        f"/api/v1/policies/{policy_id}",
        json={
            "rules": {"min_approvals": 1},
            "change_summary": "Allow 1 approval for solo maintainer",
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["current_version"] == 2

    versions = client.get(f"/api/v1/policies/{policy_id}/versions").json()
    assert len(versions) == 2

    comp = client.get(f"/api/v1/repositories/{repo.id}/compliance").json()
    assert comp["compliance_rate"] == 100.0

    prev = client.post(
        f"/api/v1/repositories/{repo.id}/governance/preview",
        json={"files": ["CONTRIBUTING.md", ".github/workflows/ci.yml"]},
    ).json()
    assert len(prev["previews"]) == 2
    assert "pytest" in prev["previews"][1]["content"]

    cp_res = client.post(f"/api/v1/repositories/{repo.id}/checkpoints/enforce")
    assert cp_res.status_code == 200
    cp_data = cp_res.json()
    assert cp_data["checkpoints_total"] == 6
    assert cp_data["org_compliant"] is False
    assert cp_data["approval_execution_id"] is not None

    org_res = client.post("/api/v1/organizations/enforce-checkpoints?contributions_only=true")
    assert org_res.status_code == 200
    assert org_res.json()["total_evaluated"] == 1
