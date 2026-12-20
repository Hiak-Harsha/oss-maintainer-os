"""Issues, Contributors, and Mentorship API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_actor
from app.db.session import get_db
from app.models.contribution import Contributor, ContributorSkill, Issue
from app.models.repository import Repository
from app.modules.issues.service import (
    audit_repository_issues,
    draft_good_first_issues,
    suggest_issue_improvement,
)
from app.modules.mentorship.service import (
    generate_issue_mentorship_guide,
    generate_onboarding_guide,
    recommend_issues_for_contributor,
)

router = APIRouter(tags=["contributions"])


class IssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    number: int
    title: str
    state: str
    author_login: str | None
    labels: list[str]
    html_url: str
    category: str
    priority: str
    severity: str
    difficulty: str
    required_skills: list[str]
    affected_modules: list[str]
    quality_score: float
    missing_information: list[str]
    recommended_action: str | None
    is_good_first_issue: bool
    is_stale: bool


class ContributorCreate(BaseModel):
    login: str = Field(min_length=1, max_length=120)
    display_name: str | None = None
    experience_level: str = Field(
        default="beginner", pattern="^(beginner|intermediate|advanced|expert)$"
    )
    interests: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)


class ContributorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    login: str
    display_name: str | None
    experience_level: str
    interests: list[str]
    familiar_areas: list[str]
    prs_submitted: int
    prs_merged: int
    issues_resolved: int
    reviews_participated: int
    onboarding_status: str
    last_active_at: datetime | None


@router.post("/repositories/{repo_id}/issues/audit", response_model=list[IssueOut])
def run_issue_audit(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[Issue]:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return audit_repository_issues(db, repo)


@router.get("/repositories/{repo_id}/good-first-issue-drafts")
def get_good_first_issue_drafts(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    """Generate evidence-backed 'good first issue' drafts from scan/AST findings."""
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return draft_good_first_issues(db, repo)


@router.get("/issues", response_model=list[IssueOut])
def list_issues(
    repository_id: int | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    category: str | None = Query(default=None),
    good_first_issue: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[Issue]:
    stmt = select(Issue)
    if repository_id is not None:
        stmt = stmt.where(Issue.repository_id == repository_id)
    if difficulty:
        stmt = stmt.where(Issue.difficulty == difficulty)
    if category:
        stmt = stmt.where(Issue.category == category)
    if good_first_issue is not None:
        stmt = stmt.where(Issue.is_good_first_issue.is_(good_first_issue))
    return list(db.scalars(stmt.order_by(Issue.id.desc()).limit(100)))


@router.get("/issues/{issue_id}/improvement")
def get_issue_improvement(
    issue_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found")
    return suggest_issue_improvement(issue)


@router.get("/issues/{issue_id}/mentorship")
def get_issue_mentorship(
    issue_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found")
    repo = db.get(Repository, issue.repository_id)
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return generate_issue_mentorship_guide(issue, repo)


@router.post("/contributors", response_model=ContributorOut, status_code=status.HTTP_201_CREATED)
def upsert_contributor(
    payload: ContributorCreate,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> Contributor:
    contrib = db.scalar(select(Contributor).where(Contributor.login == payload.login))
    if not contrib:
        contrib = Contributor(
            login=payload.login,
            display_name=payload.display_name,
            experience_level=payload.experience_level,
            interests=payload.interests,
        )
        db.add(contrib)
        db.flush()
    else:
        contrib.experience_level = payload.experience_level
        contrib.interests = payload.interests
        if payload.display_name:
            contrib.display_name = payload.display_name

    for skill in payload.skills:
        existing_skill = db.scalar(
            select(ContributorSkill).where(
                ContributorSkill.contributor_id == contrib.id,
                ContributorSkill.skill_name == skill.lower(),
            )
        )
        if not existing_skill:
            db.add(ContributorSkill(contributor_id=contrib.id, skill_name=skill.lower()))
    db.commit()
    db.refresh(contrib)
    return contrib


@router.get("/contributors", response_model=list[ContributorOut])
def list_contributors(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[Contributor]:
    return list(db.scalars(select(Contributor).order_by(Contributor.id.desc())))


@router.get("/contributors/{contributor_id}/recommendations")
def get_recommendations(
    contributor_id: int,
    repository_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[dict[str, Any]]:
    contrib = db.get(Contributor, contributor_id)
    if not contrib:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contributor not found")
    return recommend_issues_for_contributor(db, contrib, repository_id=repository_id)


@router.post("/repositories/{repo_id}/onboarding/{contributor_id}")
def onboard_contributor(
    repo_id: int,
    contributor_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    repo = db.get(Repository, repo_id)
    contrib = db.get(Contributor, contributor_id)
    if not repo or not contrib:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Repository or contributor not found"
        )
    return generate_onboarding_guide(db, repo, contrib)
