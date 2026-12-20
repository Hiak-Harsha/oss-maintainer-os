"""Repository Registry & GitHub Connection API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import ActionLevel, TokenVault, get_current_actor, get_token_vault
from app.db.session import get_db
from app.integrations.github_client import GitHubAPIError, GitHubClient
from app.models.identity import AuditEvent, GitHubConnection
from app.models.repository import Repository
from app.modules.registry.service import (
    create_github_connection,
    record_audit_event,
    register_repository,
    resolve_github_token,
    sync_repository,
)
from app.schemas.common import (
    AuditEventOut,
    GitHubConnectionCreate,
    GitHubConnectionOut,
    RepositoryOut,
    RepositoryRegister,
    RepositoryUpdate,
    SyncResultOut,
)

router = APIRouter(tags=["registry"])


@router.post(
    "/connections", response_model=GitHubConnectionOut, status_code=status.HTTP_201_CREATED
)
def add_connection(
    payload: GitHubConnectionCreate,
    db: Session = Depends(get_db),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> GitHubConnection:
    """Store an encrypted GitHub connection (never returns the token)."""
    return create_github_connection(db, payload, vault=vault, actor=actor)


@router.get("/connections", response_model=list[GitHubConnectionOut])
def list_connections(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[GitHubConnection]:
    return list(db.scalars(select(GitHubConnection).order_by(GitHubConnection.id.desc())))


@router.post("/repositories", response_model=RepositoryOut, status_code=status.HTTP_201_CREATED)
async def create_repository(
    payload: RepositoryRegister,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> Repository:
    """Register a GitHub repository and optionally sync it."""
    token = resolve_github_token(db, settings, vault, connection_id=payload.connection_id)
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    return await register_repository(db, payload, client=client, actor=actor)


@router.get("/repositories", response_model=list[RepositoryOut])
def list_repositories(
    project_group: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[Repository]:
    stmt = select(Repository).where(Repository.is_deleted.is_(False))
    if project_group:
        stmt = stmt.where(Repository.project_group == project_group)
    if category:
        stmt = stmt.where(Repository.category == category)
    return list(db.scalars(stmt.order_by(Repository.updated_at.desc())))


@router.get("/repositories/{repo_id}", response_model=RepositoryOut)
def get_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> Repository:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repo


@router.patch("/repositories/{repo_id}", response_model=RepositoryOut)
def update_repository(
    repo_id: int,
    payload: RepositoryUpdate,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> Repository:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    if payload.category is not None:
        repo.category = payload.category
    if payload.project_group is not None:
        repo.project_group = payload.project_group
    if payload.local_path is not None:
        repo.local_path = payload.local_path
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.OBSERVE,
        action_name="repository.update",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
    )
    db.commit()
    db.refresh(repo)
    return repo


@router.delete("/repositories/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> None:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    repo.is_deleted = True
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="repository.soft_delete",
        target_type="repository",
        target_id=repo.full_name,
        approved=True,
    )
    db.commit()


@router.post("/repositories/{repo_id}/sync", response_model=SyncResultOut)
async def trigger_repository_sync(
    repo_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> SyncResultOut:
    repo = db.get(Repository, repo_id)
    if not repo or repo.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    token = resolve_github_token(db, settings, vault, connection_id=repo.connection_id)
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    try:
        return await sync_repository(db, repo, client=client, actor=actor)
    except GitHubAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/registry/import-account")
async def import_account_repositories(
    include_forks: bool = False,
    include_collaborator: bool = False,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vault: TokenVault = Depends(get_token_vault),
    actor: str = Depends(get_current_actor),
) -> dict[str, object]:
    """Import repositories from the active connected GitHub account without undeleting excluded repos."""
    token = resolve_github_token(db, settings, vault)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active GitHub connection configured.",
        )
    client = GitHubClient(token=token, base_url=settings.github_api_url)
    auth_user = await client.get_authenticated_user()
    owner_filter = str(auth_user.get("login", "")).lower()
    remote_repos = await client.list_user_repositories(per_page=50)
    imported: list[str] = []
    skipped_deleted: list[str] = []
    for item in remote_repos:
        if not include_forks and item.get("fork"):
            continue
        owner_login = (item.get("owner") or {}).get("login")
        repo_name = item.get("name")
        if not owner_login or not repo_name:
            continue
        if not include_collaborator and owner_filter and owner_login.lower() != owner_filter:
            continue
        full_name = f"{owner_login}/{repo_name}"
        existing = db.scalar(select(Repository).where(Repository.full_name == full_name))
        if existing and existing.is_deleted:
            skipped_deleted.append(full_name)
            continue
        if not existing:
            repo = await register_repository(
                db,
                RepositoryRegister(
                    owner=owner_login,
                    name=repo_name,
                    sync_immediately=False,
                ),
                client=client,
                actor=actor,
            )
        else:
            repo = existing
        # Populate basic metadata from the list response immediately.
        repo.github_repo_id = item.get("id") or repo.github_repo_id
        repo.description = item.get("description") if item.get("description") is not None else repo.description
        repo.primary_language = item.get("language") or repo.primary_language
        repo.default_branch = item.get("default_branch") or repo.default_branch
        repo.is_private = bool(item.get("private", repo.is_private))
        repo.is_archived = bool(item.get("archived", repo.is_archived))
        repo.stars_count = int(item.get("stargazers_count", repo.stars_count))
        repo.forks_count = int(item.get("forks_count", repo.forks_count))
        repo.open_issues_count = int(item.get("open_issues_count", repo.open_issues_count))
        license_info = item.get("license") or {}
        if license_info.get("spdx_id"):
            repo.license_spdx = license_info["spdx_id"]
        imported.append(repo.full_name)
    db.commit()
    return {
        "imported_count": len(imported),
        "repositories": imported,
        "skipped_excluded": skipped_deleted,
    }


@router.get("/audit-events", response_model=list[AuditEventOut])
def list_audit_events(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[AuditEvent]:
    return list(db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)))
