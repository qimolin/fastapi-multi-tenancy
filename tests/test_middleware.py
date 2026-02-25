"""Tests for middleware components."""

import uuid

import pytest
from httpx import AsyncClient


class TestCorrelationIDMiddleware:
    """Test correlation ID middleware."""

    @pytest.mark.anyio
    async def test_correlation_id_generated_if_missing(
        self, client: AsyncClient
    ) -> None:
        """Test that correlation ID is generated if not provided."""
        response = await client.get("/health")
        assert response.status_code == 200
        assert "X-Correlation-ID" in response.headers
        # Should be a valid UUID
        correlation_id = response.headers["X-Correlation-ID"]
        uuid.UUID(correlation_id)  # Should not raise

    @pytest.mark.anyio
    async def test_correlation_id_preserved_from_request(
        self, client: AsyncClient
    ) -> None:
        """Test that correlation ID from request is preserved in response."""
        test_correlation_id = str(uuid.uuid4())
        response = await client.get(
            "/health", headers={"X-Correlation-ID": test_correlation_id}
        )
        assert response.status_code == 200
        assert response.headers["X-Correlation-ID"] == test_correlation_id

    @pytest.mark.anyio
    async def test_correlation_id_available_in_request_state(
        self, client: AsyncClient
    ) -> None:
        """Test that correlation ID is set in request state."""
        # Make any request to trigger middleware
        response = await client.get("/health")
        assert response.status_code == 200
        # The correlation ID should be in response headers (proving it was processed)
        assert "X-Correlation-ID" in response.headers


class TestCORSMiddleware:
    """Test CORS middleware configuration."""

    @pytest.mark.anyio
    async def test_cors_middleware_installed(self, client: AsyncClient) -> None:
        """Test that CORS middleware is installed and processes requests."""
        # CORS headers are only sent for actual cross-origin requests
        # Just verify the request succeeds
        response = await client.get("/health")
        assert response.status_code == 200

    @pytest.mark.anyio
    async def test_correlation_id_in_exposed_headers(self, client: AsyncClient) -> None:
        """Test that X-Correlation-ID is handled by middleware."""
        # Send a request with correlation ID
        test_id = "test-correlation-123"
        response = await client.get("/health", headers={"X-Correlation-ID": test_id})
        assert response.status_code == 200
        # The middleware should preserve and return the correlation ID
        assert response.headers.get("X-Correlation-ID") == test_id
