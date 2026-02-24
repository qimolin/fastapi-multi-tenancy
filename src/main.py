from typing import Any

from fastapi import FastAPI

from src.auth.router import router as auth_router
from src.config import app_settings
from src.example.router import router as example_router
from src.health.router import router as health_router
from src.tenants.router import router as tenants_router

API_PREFIX = "/api/v1"
SHOW_DOCS_ENVIRONMENT = ("local", "staging", "development")

app_configs: dict[str, Any] = {"title": app_settings.app_name}
if app_settings.environment not in SHOW_DOCS_ENVIRONMENT:
    app_configs["openapi_url"] = None
    app_configs["docs_url"] = None
    app_configs["redoc_url"] = None

app = FastAPI(**app_configs)
app.include_router(health_router)
app.include_router(tenants_router, prefix=API_PREFIX)
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(example_router, prefix=API_PREFIX)
