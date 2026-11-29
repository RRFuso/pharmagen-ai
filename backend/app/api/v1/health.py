"""Health checks (§8.5).

`live` responde sem tocar em dependência. `ready` verifica banco e Redis e
falha explicitamente quando algo está fora — dado ausente é exibido, nunca
ocultado (§11.4).
"""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from backend.app.core.logging import get_logger
from backend.app.database.session import engine
from backend.app.schemas.meta import HealthStatus

router = APIRouter(prefix="/health", tags=["health"])
log = get_logger(__name__)


@router.get("/live", response_model=HealthStatus)
def liveness() -> HealthStatus:
    return HealthStatus(status="ok", checks={"process": "ok"})


@router.get("/ready", response_model=HealthStatus)
def readiness(response: Response) -> HealthStatus:
    checks: dict[str, str] = {}

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001 - a causa precisa chegar ao operador
        checks["database"] = f"error: {type(exc).__name__}"
        log.warning("readiness.database_unavailable", error=str(exc))

    try:
        import redis

        from backend.app.core.config import get_settings

        client = redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        client.ping()
        checks["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["redis"] = f"error: {type(exc).__name__}"
        log.warning("readiness.redis_unavailable", error=str(exc))

    healthy = all(value == "ok" for value in checks.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthStatus(status="ok" if healthy else "degraded", checks=checks)
