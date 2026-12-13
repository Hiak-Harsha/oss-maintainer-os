"""AI Agents & Maintainer Command Center API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_actor
from app.db.session import get_db
from app.modules.agents.orchestrator import AGENT_REGISTRY, AgentOutput, run_agent

router = APIRouter(tags=["agents"])


class CommandQueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    repository_id: int | None = None
    use_llm: bool = True


class AgentRunRequest(BaseModel):
    query: str = Field(default="Summarize current status and top recommendations.", max_length=1000)
    repository_id: int | None = None
    use_llm: bool = True


@router.get("/agents")
def list_agents(_actor: str = Depends(get_current_actor)) -> list[dict[str, Any]]:
    return [
        {
            "name": spec.name,
            "responsibility": spec.responsibility,
            "max_permission": str(spec.max_permission),
            "allowed_tools": list(spec.allowed_tools),
        }
        for spec in AGENT_REGISTRY.values()
    ]


@router.post("/agents/{agent_name}/run", response_model=AgentOutput)
async def execute_agent(
    agent_name: str,
    payload: AgentRunRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(get_current_actor),
) -> AgentOutput:
    if agent_name not in AGENT_REGISTRY:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown agent")
    return await run_agent(
        db,
        agent_name=agent_name,
        query=payload.query,
        repository_id=payload.repository_id,
        use_llm=payload.use_llm,
        settings=settings,
    )


@router.post("/command-center/query", response_model=AgentOutput)
async def command_center_query(
    payload: CommandQueryRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(get_current_actor),
) -> AgentOutput:
    return await run_agent(
        db,
        agent_name="analytics_analyst",
        query=payload.query,
        repository_id=payload.repository_id,
        use_llm=payload.use_llm,
        settings=settings,
    )
