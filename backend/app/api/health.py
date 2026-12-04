from __future__ import annotations

from fastapi import APIRouter, Response

from app.config import get_settings
from app.inference.registry import get_registry
from app.observability.metrics import metrics_payload
from app.queue.jobs import get_queue
from app.runtime import get_model_status
from app.schemas import HealthResponse, ModelStatus

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    status = get_model_status()
    models = [
        ModelStatus(name=name, ready=bool(info.get("ready")), detail=info.get("detail"))
        for name, info in status.items()
    ]
    queue_backend = "redis" if get_queue()._redis is not None else "memory"
    return HealthResponse(
        status="ok",
        runtime=settings.runtime_mode,
        privacy_mode=settings.runtime_mode,
        models=models,
        queue=queue_backend,
    )


@router.get("/api/ready")
def ready() -> dict:
    settings = get_settings()
    checks = {"database": True, "queue": True}
    try:
        from app.db.session import get_engine
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        checks["database"] = False
    try:
        get_queue()
    except Exception:  # noqa: BLE001
        checks["queue"] = False
    ok = all(checks.values())
    return {"ready": ok, "checks": checks, "runtime": settings.runtime_mode}


@router.get("/metrics")
def prometheus_metrics():
    settings = get_settings()
    if not settings.prometheus_enabled:
        return Response(status_code=404)
    # Refresh cache metrics
    stats = get_registry().cache_stats()
    from app.observability import metrics as m

    if stats["hits"]:
        pass  # counters are cumulative via registry usage in future; expose gauge via text
    payload, ctype = metrics_payload()
    return Response(content=payload, media_type=ctype)
