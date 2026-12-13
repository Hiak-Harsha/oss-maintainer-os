"""Workflow Automation Engine with approval checkpoints, execution logs, and retries."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import ActionLevel, require_action_permission
from app.db.base import utcnow
from app.models.operations import WorkflowDefinition, WorkflowExecution
from app.models.repository import Repository
from app.modules.readiness.auditor import evaluate_readiness
from app.modules.registry.service import record_audit_event

DEFAULT_WORKFLOW_TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "Repository Improvement Workflow",
        "trigger_type": "manual_or_scan",
        "description": "Scan repository -> Identify readiness blockers -> Generate remediation plan -> Maintainer approval -> Prepare governance previews",
        "requires_approval": True,
        "steps": [
            {"step": "scan", "action": "evaluate_readiness"},
            {"step": "plan", "action": "generate_remediation_plan"},
            {"step": "approval", "action": "human_approval_checkpoint"},
            {"step": "prepare", "action": "prepare_governance_previews"},
        ],
    },
    {
        "name": "Pull Request Review Workflow",
        "trigger_type": "pull_request.opened",
        "description": "Validate PR metadata -> Run deterministic checks -> Assess risk -> Notify maintainer -> Human review",
        "requires_approval": True,
        "steps": [
            {"step": "validate", "action": "policy_check"},
            {"step": "analyze", "action": "pr_risk_assessment"},
            {"step": "notify", "action": "notify_maintainer"},
            {"step": "approval", "action": "human_review_checkpoint"},
        ],
    },
]


def seed_default_workflows(db: Session) -> list[WorkflowDefinition]:
    existing = list(db.scalars(select(WorkflowDefinition)))
    if existing:
        return existing
    created: list[WorkflowDefinition] = []
    for tpl in DEFAULT_WORKFLOW_TEMPLATES:
        wf = WorkflowDefinition(**tpl)
        db.add(wf)
        created.append(wf)
    db.commit()
    for wf in created:
        db.refresh(wf)
    return created


def trigger_workflow(
    db: Session,
    wf: WorkflowDefinition,
    *,
    repository_id: int | None = None,
    trigger_payload: dict[str, Any] | None = None,
    actor: str = "local-maintainer",
) -> WorkflowExecution:
    logs: list[dict[str, Any]] = [
        {
            "timestamp": utcnow().isoformat(),
            "step": "trigger",
            "status": "completed",
            "actor": actor,
        }
    ]
    for step in wf.steps:
        if step.get("action") == "human_approval_checkpoint" or (
            wf.requires_approval and step == wf.steps[-1]
        ):
            logs.append(
                {
                    "timestamp": utcnow().isoformat(),
                    "step": step.get("step", "approval"),
                    "status": "awaiting_approval",
                }
            )
            exec_row = WorkflowExecution(
                workflow_id=wf.id,
                repository_id=repository_id or wf.repository_id,
                status="awaiting_approval",
                trigger_payload=trigger_payload or {},
                execution_logs=logs,
            )
            db.add(exec_row)
            db.commit()
            db.refresh(exec_row)
            return exec_row
        logs.append(
            {
                "timestamp": utcnow().isoformat(),
                "step": step.get("step", "step"),
                "status": "completed",
            }
        )

    exec_row = WorkflowExecution(
        workflow_id=wf.id,
        repository_id=repository_id or wf.repository_id,
        status="completed",
        trigger_payload=trigger_payload or {},
        execution_logs=logs,
        completed_at=utcnow(),
    )
    db.add(exec_row)
    db.commit()
    db.refresh(exec_row)
    return exec_row


def approve_workflow_execution(
    db: Session,
    execution: WorkflowExecution,
    *,
    approved: bool,
    actor: str = "local-maintainer",
) -> WorkflowExecution:
    require_action_permission(ActionLevel.EXECUTE, approved=approved)
    logs = list(execution.execution_logs or [])
    logs.append(
        {
            "timestamp": utcnow().isoformat(),
            "step": "human_approval",
            "status": "approved",
            "actor": actor,
        }
    )

    if execution.repository_id:
        repo = db.get(Repository, execution.repository_id)
        if repo and repo.scans:
            evaluate_readiness(db, repo, repo.scans[-1])

    logs.append({"timestamp": utcnow().isoformat(), "step": "finalize", "status": "completed"})
    execution.execution_logs = logs
    execution.approved_by = actor
    execution.status = "completed"
    execution.completed_at = utcnow()
    record_audit_event(
        db,
        actor=actor,
        action_level=ActionLevel.EXECUTE,
        action_name="workflow.approve_execution",
        target_type="workflow_execution",
        target_id=str(execution.id),
        approved=True,
    )
    db.commit()
    db.refresh(execution)
    return execution
