"""Organization, repository registry, scans, readiness, and security findings."""

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    github_org_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    login: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    repositories: Mapped[list["Repository"]] = relationship(back_populates="organization")


class Repository(Base, TimestampMixin):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    github_repo_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    organization_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    connection_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("github_connections.id", ondelete="SET NULL"), nullable=True
    )
    owner: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(280), unique=True, nullable=False, index=True)
    html_url: Mapped[str] = mapped_column(String(500), nullable=False)
    local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    project_group: Mapped[str] = mapped_column(String(80), default="default", nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    stars_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    forks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    open_issues_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    license_spdx: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_etag: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped[Organization | None] = relationship(back_populates="repositories")
    settings: Mapped["RepositorySettings | None"] = relationship(
        back_populates="repository", uselist=False, cascade="all, delete-orphan"
    )
    scans: Mapped[list["RepositoryScan"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    readiness_assessments: Mapped[list["ReadinessAssessment"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class RepositorySettings(Base, TimestampMixin):
    __tablename__ = "repository_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    sync_interval_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    auto_scan_on_push: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_approval_for_write: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enabled_channels: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["in_app"], nullable=False
    )
    custom_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    repository: Mapped[Repository] = relationship(back_populates="settings")


class RepositoryScan(Base):
    __tablename__ = "repository_scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_source: Mapped[str] = mapped_column(String(32), default="local_and_github", nullable=False)
    detected_stacks: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    structure_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    quality_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    documentation_status: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    github_config_status: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    findings: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    health_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    repository: Mapped[Repository] = relationship(back_populates="scans")


class ReadinessAssessment(Base):
    __tablename__ = "readiness_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    readiness_tier: Mapped[str] = mapped_column(String(40), nullable=False)
    category_scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    criteria_results: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    critical_blockers: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_docs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_automation: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_policies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    remediation_plan: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    repository: Mapped[Repository] = relationship(back_populates="readiness_assessments")


class SecurityFinding(Base, TimestampMixin):
    __tablename__ = "security_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    remediation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
