"""Tests for audit log output."""

from __future__ import annotations

import json
from typing import Any

import pytest
from httpx import AsyncClient

from src.config import settings
from src.audit.constants import AUDIT_STATUS_SUCCESS, AUDIT_STATUS_FAILURE

pytestmark = pytest.mark.integration


@pytest.fixture()
def audit_log_path(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Reset audit logger and point it at a temp file."""
    from src.audit import utils as audit_utils

    log_path = tmp_path / "audit.log"
    monkeypatch.setattr(settings, "audit_log_path", str(log_path))
    monkeypatch.setattr(settings, "audit_log_max_bytes", 1024 * 1024)
    monkeypatch.setattr(settings, "audit_log_backup_count", 1)

    audit_utils._CONFIGURED = False
    for handler in list(audit_utils._AUDIT_LOGGER.handlers):
        audit_utils._AUDIT_LOGGER.removeHandler(handler)

    yield log_path

    for handler in list(audit_utils._AUDIT_LOGGER.handlers):
        audit_utils._AUDIT_LOGGER.removeHandler(handler)


def _read_audit_lines(log_path: Any) -> list[dict[str, Any]]:
    lines = log_path.read_text().strip().splitlines()
    return [json.loads(line) for line in lines if line.strip()]


@pytest.mark.asyncio
async def test_audit_login_success(
    client: AsyncClient,
    test_admin_user: dict[str, Any],
    audit_log_path: Any,
) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": test_admin_user["email"], "password": "password123"},
    )
    assert response.status_code == 200

    entries = _read_audit_lines(audit_log_path)
    assert any(
        entry.get("action") == "auth.login" and entry.get("status") == AUDIT_STATUS_SUCCESS
        for entry in entries
    )


@pytest.mark.asyncio
async def test_audit_login_failure(
    client: AsyncClient,
    test_admin_user: dict[str, Any],
    audit_log_path: Any,
) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": test_admin_user["email"], "password": "wrongpassword"},
    )
    assert response.status_code == 401

    entries = _read_audit_lines(audit_log_path)
    assert any(
        entry.get("action") == "auth.login"
        and entry.get("status") == AUDIT_STATUS_FAILURE
        and entry.get("details", {}).get("email") == test_admin_user["email"]
        for entry in entries
    )


@pytest.mark.asyncio
async def test_audit_tenant_create_success(
    client: AsyncClient,
    audit_log_path: Any,
) -> None:
    response = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Audit Tenant",
            "owner_email": "audit-owner@test.com",
            "owner_password": "password123",
        },
    )
    assert response.status_code == 201

    entries = _read_audit_lines(audit_log_path)
    assert any(
        entry.get("action") == "tenant.create" and entry.get("status") == AUDIT_STATUS_SUCCESS
        for entry in entries
    )


@pytest.mark.asyncio
async def test_audit_post_create_success(
    client: AsyncClient,
    admin_auth_headers: dict[str, str],
    audit_log_path: Any,
) -> None:
    response = await client.post(
        "/api/v1/posts/",
        json={"title": "Audit Post", "content": "Audit content"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 201

    entries = _read_audit_lines(audit_log_path)
    assert any(
        entry.get("action") == "post.create" and entry.get("status") == AUDIT_STATUS_SUCCESS
        for entry in entries
    )
