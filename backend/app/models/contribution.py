"""Contributors, skills, issues, pull requests, reviews, commits, and CI runs."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utcnow


class Contributor(Base, TimestampMixin):
    __tablename__ = "contributors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    github_user_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    login: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    display_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    experience_level: Mapped[str] = mapped_column(String(32), default="beginner", nullable=False)
    interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    familiar_areas: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    prs_submitted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prs_merged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issues_resolved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reviews_participated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    onboarding_status: Mapped[str] = mapped_column(
        String(32), default="not_started", nullable=False
    )
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ContributorSkill(Base, TimestampMixin):
    __tablename__ = "contributor_skills"
    __table_args__ = (
        UniqueConstraint("contributor_id", "skill_name", name="uq_contributor_skill"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contributor_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("contributors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(80), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(32), default="intermediate", nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Issue(Base, TimestampMixin):
    __tablename__ = "issues"
    __table_args__ = (UniqueConstraint("repository_id", "number", name="uq_repo_issue_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    github_issue_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    state: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)
    author_login: Mapped[str | None] = mapped_column(String(120), nullable=True)
    labels: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    html_url: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="triage", nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), default="intermediate", nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    affected_modules: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    missing_information: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    recommended_action: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_good_first_issue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    github_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    github_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PullRequest(Base, TimestampMixin):
    __tablename__ = "pull_requests"
    __table_args__ = (UniqueConstraint("repository_id", "number", name="uq_repo_pr_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    github_pr_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    state: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)
    is_draft: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    merged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    author_login: Mapped[str | None] = mapped_column(String(120), nullable=True)
    head_branch: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    base_branch: Mapped[str] = mapped_column(String(200), default="main", nullable=False)
    html_url: Mapped[str] = mapped_column(String(500), nullable=False)
    changed_files_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    additions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deletions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    linked_issue_numbers: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    ci_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    readiness_status: Mapped[str] = mapped_column(
        String(48), default="needs_investigation", nullable=False
    )
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    deterministic_findings: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    ai_suggestions: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    github_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    github_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    merged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PRReview(Base):
    __tablename__ = "pr_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pull_request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_login: Mapped[str] = mapped_column(String(120), nullable=False)
    review_state: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checklist_results: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class CommitRecord(Base):
    __tablename__ = "commits"
    __table_args__ = (UniqueConstraint("repository_id", "sha", name="uq_repo_commit_sha"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sha: Mapped[str] = mapped_column(String(64), nullable=False)
    author_login: Mapped[str | None] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_conventional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CIRun(Base):
    __tablename__ = "ci_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    github_run_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    workflow_name: Mapped[str] = mapped_column(String(200), nullable=False)
    branch: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    conclusion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    html_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
