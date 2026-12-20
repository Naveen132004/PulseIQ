"""Liveness and readiness probes."""

from fastapi import APIRouter, Response

from app.core.version import VERSION
from app.schemas.system import HealthResponse, ReadyResponse
from app.services.health import run_checks

router = APIRouter(tags=["system"])


@router.get("/health", summary="Is the process running?")
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=VERSION)


@router.get(
    "/ready",
    summary="Are the dependencies reachable?",
    responses={503: {"model": ReadyResponse}},
)
def ready(response: Response) -> ReadyResponse:
    checks = run_checks()
    healthy = all(checks.values())
    if not healthy:
        response.status_code = 503
    return ReadyResponse(status="ready" if healthy else "degraded", checks=checks)
