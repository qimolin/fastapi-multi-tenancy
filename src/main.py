import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from redis import asyncio as aioredis
from sqlalchemy import text

from src.auth.router import router as auth_router
from src.config import settings
from src.database import engine
from src.example.router import router as example_router
from src.exception_handlers import (
    generic_exception_handler,
    validation_exception_handler,
)
from src.health.router import router as health_router
from src.logging_config import configure_logging
from src.middleware import CorrelationIDMiddleware
from src.tenants.router import router as tenants_router

configure_logging()

logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"
SHOW_DOCS_ENVIRONMENT = ("local", "staging", "development")

app_configs: dict[str, Any] = {"title": settings.app_name}
if settings.environment not in SHOW_DOCS_ENVIRONMENT:
    app_configs["openapi_url"] = None
    app_configs["docs_url"] = None
    app_configs["redoc_url"] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager for startup and shutdown events."""
    # Startup logic
    logger.info(f"Starting {settings.app_name} in {settings.environment} environment")
    logger.info(f"Database: {settings.database_url}")
    logger.info(f"Redis: {settings.redis_url}")

    # Check database connectivity
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✓ Database connected")
    except Exception as e:
        logger.error(f"✗ Failed to connect to database: {e}")
        raise

    # Check Redis connectivity
    try:
        redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        await redis.ping()  # type: ignore
        await redis.aclose()
        logger.info("✓ Redis connected")
    except Exception as e:
        logger.error(f"✗ Failed to connect to Redis: {e}")
        raise

    logger.info(f"Application ready at {settings.app_name}")

    yield

    # Shutdown logic
    logger.info(f"Shutting down {settings.app_name}")
    try:
        await engine.dispose()
        logger.info("✓ Database connections closed")
    except Exception as e:
        logger.error(f"✗ Error closing database: {e}")


app_configs["lifespan"] = lifespan
app = FastAPI(**app_configs)

# Add middlewares
app.add_middleware(CorrelationIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Correlation-ID"],
)

# Register exception handlers
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Register routers
app.include_router(health_router)
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(tenants_router, prefix=API_PREFIX)
app.include_router(example_router, prefix=API_PREFIX)
