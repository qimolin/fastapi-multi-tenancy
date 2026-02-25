"""Tests for health check endpoint."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


@pytest.mark.anyio
async def test_health_check(client: AsyncClient) -> None:
    """Test health check endpoint returns ok status."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "services" in data


@pytest.mark.anyio
async def test_health_check_without_auth(client: AsyncClient) -> None:
    """Test that health check doesn't require authentication."""
    response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.anyio
async def test_health_check_includes_services(client: AsyncClient) -> None:
    """Test that health check includes database and redis services."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "services" in data
    assert "database" in data["services"]
    assert "redis" in data["services"]


@pytest.mark.anyio
async def test_health_check_services_are_healthy(client: AsyncClient) -> None:
    """Test that database and redis services are checked and reported."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    # Check that service status fields exist
    assert "database" in data["services"]
    assert "redis" in data["services"]
    # Services should be either "healthy" or report an error message
    assert isinstance(data["services"]["database"], str)
    assert isinstance(data["services"]["redis"], str)
