"""Core Pydantic schemas for Phase 1 foundation."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GitHubConnectionCreate(BaseModel):
    account_login: str = Field(min_length=1, max_length=100)
    account_type: str = Field(default="user", pattern="^(user|organization)$")
    auth_mode: str = Field(default="pat", pattern="^(pat|github_app|oauth)$")
    token: str = Field(min_length=4)
    scopes: list[str] = Field(default_factory=lambda: ["repo", "read:org"])
    permission_level: str = Field(
        default="observe", pattern="^(observe|recommend|prepare|execute)$"
    )


class GitHubConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_login: str
    account_type: str
    auth_mode: str
    scopes: list[str]
    permission_level: str
    is_active: bool
    last_verified_at: datetime | None
    created_at: datetime


class RepositoryRegister(BaseModel):
    owner: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=150)
    local_path: str | None = None
    category: str = "general"
    project_group: str = "default"
    connection_id: int | None = None
    sync_immediately: bool = True


class RepositoryUpdate(BaseModel):
    category: str | None = None
    project_group: str | None = None
    local_path: str | None = None


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    github_repo_id: int | None
    owner: str
    name: str
    full_name: str
    html_url: str
    local_path: str | None
    description: str | None
    primary_language: str | None
    default_branch: str
    is_private: bool
    is_archived: bool
    category: str
    project_group: str
    topics: list[str]
    stars_count: int
    forks_count: int
    open_issues_count: int
    license_spdx: str | None
    last_synced_at: datetime | None
    created_at: datetime


class SyncResultOut(BaseModel):
    repository_id: int
    full_name: str
    issues_synced: int
    prs_synced: int
    commits_synced: int
    ci_runs_synced: int
    not_modified: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: str
    action_level: str
    action_name: str
    target_type: str
    target_id: str
    approved: bool
    details: dict[str, Any]
    created_at: datetime
