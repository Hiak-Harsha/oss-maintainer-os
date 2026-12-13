"""Workflow Automation API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_actor
from app.db.session import get_db
from app.models.operations import WorkflowDefinition, WorkflowExecution
from app.modules.workflows.service import (
    approve_workflow_execution,
    seed_default_workflows,
    trigger_workflow,
)

router = APIRouter(tags=["workflows"])


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    trigger_type: str = Field(min_length=2, max_length=64)
    description: str = ""
    repository_id: int | None = None
    requires_approval: bool = True
    steps: list[dict[str, Any]] = Field(default_factory=list)


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int | None
    name: str
    trigger_type: str
    description: str
    steps: list[dict[str, Any]]
    requires_approval: bool
    is_active: bool
    created_at: datetime


class WorkflowExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: int
    repository_id: int | None
    status: str
    trigger_payload: dict[str, Any]
    execution_logs: list[dict[str, Any]]
    approved_by: str | None
    retry_count: int
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class TriggerRequest(BaseModel):
    repository_id: int | None = None
    trigger_payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    approved: bool = True


@router.get("/workflows", response_model=list[WorkflowOut])
def list_workflows(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[WorkflowDefinition]:
    seed_default_workflows(db)
    return list(db.scalars(select(WorkflowDefinition).order_by(WorkflowDefinition.id.desc())))


@router.post("/workflows", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> WorkflowDefinition:
    wf = WorkflowDefinition(
        name=payload.name,
        trigger_type=payload.trigger_type,
        description=payload.description,
        repository_id=payload.repository_id,
        requires_approval=payload.requires_approval,
        steps=payload.steps,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return wf


@router.post("/workflows/{workflow_id}/trigger", response_model=WorkflowExecutionOut)
def run_workflow(
    workflow_id: int,
    payload: TriggerRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> WorkflowExecution:
    wf = db.get(WorkflowDefinition, workflow_id)
    if not wf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return trigger_workflow(
        db,
        wf,
        repository_id=payload.repository_id,
        trigger_payload=payload.trigger_payload,
        actor=actor,
    )


@router.get("/workflow-executions", response_model=list[WorkflowExecutionOut])
def list_executions(
    db: Session = Depends(get_db),
    _actor: str = Depends(get_current_actor),
) -> list[WorkflowExecution]:
    return list(
        db.scalars(select(WorkflowExecution).order_by(WorkflowExecution.id.desc()).limit(50))
    )


@router.post("/workflow-executions/{execution_id}/approve", response_model=WorkflowExecutionOut)
def approve_execution(
    execution_id: int,
    payload: ApprovalRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(get_current_actor),
) -> WorkflowExecution:
    execution = db.get(WorkflowExecution, execution_id)
    if not execution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    return approve_workflow_execution(db, execution, approved=payload.approved, actor=actor)
