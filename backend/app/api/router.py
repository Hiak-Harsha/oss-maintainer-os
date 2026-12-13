"""Central API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import (
    agents,
    analytics_notifications,
    contributions,
    ecosystem,
    governance,
    health,
    intelligence,
    pull_requests,
    registry,
    workflows,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(registry.router)
api_router.include_router(intelligence.router)
api_router.include_router(governance.router)
api_router.include_router(contributions.router)
api_router.include_router(pull_requests.router)
api_router.include_router(analytics_notifications.router)
api_router.include_router(agents.router)
api_router.include_router(workflows.router)
api_router.include_router(ecosystem.router)
