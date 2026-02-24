"""Tests for tenants domain."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
class TestTenantsRouter:
    """Tests for tenant endpoints."""

    async def test_create_tenant_success(
        self,
        client: AsyncClient,
    ) -> None:
        """Test successful tenant creation."""
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Test Company",
                "owner_email": "owner@testcompany.com",
                "owner_password": "password123",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Company"
        assert "id" in data

    async def test_create_tenant_duplicate_name(
        self,
        client: AsyncClient,
        test_tenant,
    ) -> None:
        """Test creating tenant with duplicate name fails."""
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": test_tenant["name"],
                "owner_email": "owner@testcompany.com",
                "owner_password": "password123",
            },
        )
        assert response.status_code == 409

    async def test_create_tenant_invalid_email(
        self,
        client: AsyncClient,
    ) -> None:
        """Test creating tenant with invalid email."""
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Invalid Email Test",
                "owner_email": "not-an-email",
                "owner_password": "password123",
            },
        )
        assert response.status_code == 422

    async def test_create_tenant_weak_password(
        self,
        client: AsyncClient,
    ) -> None:
        """Test creating tenant with weak password."""
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Weak Password Test",
                "owner_email": "owner@weaktest.com",
                "owner_password": "123",
            },
        )
        assert response.status_code == 422

    async def test_owner_can_login_after_creation(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that tenant owner can login after creation."""
        # Create tenant
        create_response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Login Test",
                "owner_email": "owner@logintest.com",
                "owner_password": "password123",
            },
        )
        assert create_response.status_code == 201

        # Login as owner
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "owner@logintest.com",
                "password": "password123",
            },
        )
        assert login_response.status_code == 200
        data = login_response.json()
        assert "access_token" in data

    async def test_owner_is_automatically_admin(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that tenant creator is automatically assigned admin role."""
        # Create tenant
        create_response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Admin Test",
                "owner_email": "owner@admintest.com",
                "owner_password": "password123",
            },
        )
        assert create_response.status_code == 201

        # Login
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "owner@admintest.com",
                "password": "password123",
            },
        )
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Check role
        me_response = await client.get("/api/v1/auth/me", headers=headers)
        assert me_response.status_code == 200
        assert me_response.json()["role"] == "admin"

    async def test_cannot_create_duplicate_email_across_tenants(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that the same email cannot be used across different tenants.
        
        Note: This depends on whether your system allows email reuse across tenants.
        Current implementation uses unique constraint on email globally.
        """
        # Create first tenant with owner
        await client.post(
            "/api/v1/tenants",
            json={
                "name": "First Tenant",
                "owner_email": "shared@test.com",
                "owner_password": "password123",
            },
        )

        # Try to create second tenant with same email
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Second Tenant",
                "owner_email": "shared@test.com",
                "owner_password": "password123",
            },
        )
        # Should fail with 409 Conflict
        assert response.status_code == 409

    async def test_tenant_name_must_be_unique(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that tenant names must be unique."""
        # Create first tenant
        await client.post(
            "/api/v1/tenants",
            json={
                "name": "Unique Name",
                "owner_email": "owner1@test.com",
                "owner_password": "password123",
            },
        )

        # Try to create second tenant with same name
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Unique Name",
                "owner_email": "owner2@test.com",
                "owner_password": "password123",
            },
        )
        assert response.status_code == 409
