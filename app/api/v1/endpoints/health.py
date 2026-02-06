import logging

from fastapi import APIRouter
import redis.asyncio as redis

from app.config.settings import settings
from app.schemas.responses import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.

    Returns the service status and dependency health.
    """
    dependencies = {}

    # Check Redis
    try:
        client = redis.from_url(settings.redis_url, encoding="utf-8")
        await client.ping()
        await client.close()
        dependencies["redis"] = "healthy"
    except Exception as e:
        logger.warning(f"Redis health check failed: {e}")
        dependencies["redis"] = "unhealthy"

    # Check OpenAI (just verify key is set)
    if settings.openai_api_key and settings.openai_api_key.startswith("sk-"):
        dependencies["openai"] = "configured"
    else:
        dependencies["openai"] = "not_configured"

    # Check backend URLs are configured
    dependencies["cvprep_backend"] = "configured" if settings.cvprep_backend_url else "not_configured"
    dependencies["stepmode_backend"] = "configured" if settings.stepmode_backend_url else "not_configured"

    # Determine overall status
    critical_deps = ["redis"]
    status = "healthy"
    for dep in critical_deps:
        if dependencies.get(dep) == "unhealthy":
            status = "degraded"
            break

    return HealthResponse(
        status=status,
        version="0.1.0",
        dependencies=dependencies,
    )


@router.get("/ready")
async def readiness_check():
    """
    Readiness check for Kubernetes/orchestrators.

    Returns 200 if the service is ready to receive traffic.
    """
    # Check Redis connectivity
    try:
        client = redis.from_url(settings.redis_url, encoding="utf-8")
        await client.ping()
        await client.close()
    except Exception:
        return {"ready": False, "reason": "Redis not available"}

    return {"ready": True}


@router.get("/live")
async def liveness_check():
    """
    Liveness check for Kubernetes/orchestrators.

    Returns 200 if the service is alive.
    """
    return {"alive": True}
