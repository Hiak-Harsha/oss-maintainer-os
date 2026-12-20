"""Pull Request Intelligence & Review API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import ActionLevel, TokenVault, get_current_actor, get_token_vault
from app.db.session import get_db
from app.integrations.github_bot import post_pr_advisory_comment, publish_pr_check_run
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.contribution import PRReview, PullRequest
from app.models.repository import Repository
from app.modules.pull_requests.service import analyze_pull_request, record_pr_review
from app.modules.registry.service import record_audit_event, resolve_github_token

router = APIRouter(tags=["pull_requests"])


class PullRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    number: int
    title: str
    state: str
    is_draft: bool
    merged: bool
    author_login: str | None
    head_branch: str
    base_branch: str
    html_url: str
    changed_files_count: int
    additions: int
    deletions: int
    linked_issue_numbers: list[int]
    ci_status: str
    readiness_status: str
    risk_score: float
    deterministic_findings: list[dict[str, Any]]
    ai_suggestions: list[dict[str, Any]]


class PRReviewCreate(BaseModel):
    reviewer_login: str = "local-maintainer"
    review_state: str = Field(pattern="^(commented|changes_requested|approved)$")
    summary: str = ""
    checklist_results: dict[str, bool] = Field(default_factory=dict)


class PRReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pull_request_id: int
    reviewer_login: str
    review_state: str
    summary: str
    checklist_results: dict[str, bool]
    created_at: datetime


@router.get("/pull-requests", response_model=list[PullRequestOut])
def list_pull_requests(
    repository_id: int | None = Query(default=None),
    state: str | None = Query(default=None),
    readiness_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[PullRequest]:
    stmt = select(PullRequest)
    if repository_id is not None:
        stmt = stmt.where(PullRequest.repository_id == repository_id)
    if state:
        stmt = stmt.where(PullRequest.state == state)
    if readiness_status:
        stmt = stmt.where(PullRequest.readiness_status == readiness_status)
    return list(db.scalars(stmt.order_by(PullRequest.id.desc()).limit(100)))


@router.post("/pull-requests/{pr_id}/analyze", response_model=PullRequestOut)
async def run_pr_analysis(
    pr_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> PullRequest:
    pr = db.get(PullRequest, pr_id)
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pull request not found")
    repo = db.get(Repository, pr.repository_id)
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    analyzed = await analyze_pull_request(db, repo, pr, client=client)
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.RECOMMEND,
        action_name="pull_request.analyze",
        target_type="pull_request",
        target_id=f"{repo.full_name}#{pr.number}",
        approved=True,
        details={"readiness": analyzed.readiness_status, "risk_score": analyzed.risk_score},
    )
    db.commit()
    return analyzed


@router.post(
    "/pull-requests/{pr_id}/reviews",
    response_model=PRReviewOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_pr_review(
    pr_id: int,
    payload: PRReviewCreate,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> PRReview:
    pr = db.get(PullRequest, pr_id)
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pull request not found")
    review = record_pr_review(
        db,
        pr,
        reviewer_login=payload.reviewer_login,
        review_state=payload.review_state,
        summary=payload.summary,
        checklist_results=payload.checklist_results,
    )
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.PREPARE,
        action_name="pull_request.review_recorded",
        target_type="pull_request",
        target_id=str(pr.id),
        approved=True,
        details={"review_state": payload.review_state},
    )
    db.commit()
    return review


@router.get("/pull-requests/{pr_id}/reviews", response_model=list[PRReviewOut])
def list_pr_reviews(
    pr_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[PRReview]:
    """List recorded review checklists for a pull request."""
    return list(
        db.scalars(
            select(PRReview)
            .where(PRReview.pull_request_id == pr_id)
            .order_by(PRReview.id.desc())
        )
    )


class PostCommentRequest(BaseModel):
    approved: bool = False
    comment_body: str | None = None


@router.post("/pull-requests/{pr_id}/post-comment")
async def post_pr_comment_as_bot(
    pr_id: int,
    payload: PostCommentRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Post an approved advisory review comment onto GitHub PR."""
    pr = db.get(PullRequest, pr_id)
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pull request not found")
    repo = db.get(Repository, pr.repository_id)
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub token required")
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    try:
        return await post_pr_advisory_comment(
            db,
            repo,
            pr,
            client=client,
            approved=payload.approved,
            comment_body=payload.comment_body,
            actor=actor,
        )
    except GitHubAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


class PublishCheckRequest(BaseModel):
    approved: bool = False
    head_sha: str = Field(min_length=7, max_length=64)


@router.post("/pull-requests/{pr_id}/publish-check")
async def publish_pr_check(
    pr_id: int,
    payload: PublishCheckRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> dict[str, Any]:
    """Publish a native GitHub Check Run ('OSS Governance Gate') for a PR."""
    pr = db.get(PullRequest, pr_id)
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pull request not found")
    repo = db.get(Repository, pr.repository_id)
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    if not token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub token required")
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    try:
        return await publish_pr_check_run(
            db,
            repo,
            pr,
            client=client,
            approved=payload.approved,
            head_sha=payload.head_sha,
            actor=actor,
        )
    except GitHubAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
