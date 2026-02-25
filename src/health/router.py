from typing import Any

from fastapi import APIRouter
from redis import asyncio as aioredis
from sqlalchemy import text

from src.database import engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Check application and dependency health."""
    result: dict[str, Any] = {"status": "ok", "services": {}}

    # Check database
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        result["services"]["database"] = "healthy"
    except Exception as e:
        result["services"]["database"] = f"unhealthy: {str(e)}"
        result["status"] = "degraded"

    # Check Redis
    try:
        from src.config import settings

        redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        await redis.ping()  # type: ignore
        await redis.aclose()
        result["services"]["redis"] = "healthy"
    except Exception as e:
        result["services"]["redis"] = f"unhealthy: {str(e)}"
        result["status"] = "degraded"

    return result
