"""Phase 4 verification tests: Issue auditing, quality scoring, and contributor mentorship."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.contribution import Issue
from app.models.repository import Repository


def test_issue_audit_and_contributor_mentorship(client: TestClient, db_session: Session) -> None:
    repo = Repository(
        owner="Hiak-Harsha",
        name="mentor-demo",
        full_name="Hiak-Harsha/mentor-demo",
        html_url="https://github.com/Hiak-Harsha/mentor-demo",
        primary_language="Python",
    )
    db_session.add(repo)
    db_session.flush()

    db_session.add(
        Issue(
            repository_id=repo.id,
            number=10,
            title="Fix typo in README.md installation section",
            body="In README.md, the pytest command should use `-v`. Acceptance criteria: docs updated.",
            state="open",
            labels=["good first issue", "documentation"],
            html_url="https://github.com/Hiak-Harsha/mentor-demo/issues/10",
        )
    )
    db_session.add(
        Issue(
            repository_id=repo.id,
            number=11,
            title="[CRITICAL] Auth bypass on /admin",
            body="Missing auth check.",
            state="open",
            labels=["bug"],
            html_url="https://github.com/Hiak-Harsha/mentor-demo/issues/11",
        )
    )
    db_session.commit()

    audit_res = client.post(f"/api/v1/repositories/{repo.id}/issues/audit")
    assert audit_res.status_code == 200
    issues = audit_res.json()
    assert len(issues) == 2

    gfi = next(i for i in issues if i["number"] == 10)
    assert gfi["difficulty"] == "beginner"
    assert gfi["is_good_first_issue"] is True

    sec = next(i for i in issues if i["number"] == 11)
    assert sec["category"] == "security"
    assert sec["severity"] == "critical"
    assert len(sec["missing_information"]) > 0

    contrib_res = client.post(
        "/api/v1/contributors",
        json={"login": "newbie-dev", "experience_level": "beginner", "skills": ["python", "docs"]},
    )
    assert contrib_res.status_code == 201
    contrib_id = contrib_res.json()["id"]

    onboard = client.post(f"/api/v1/repositories/{repo.id}/onboarding/{contrib_id}")
    assert onboard.status_code == 200
    assert onboard.json()["recommended_issues"][0]["number"] == 10
