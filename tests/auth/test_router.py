"""Integration tests for authentication router - critical workflows only."""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


@pytest.mark.anyio
class TestAuthenticationRouter:
    """Tests for critical auth endpoints."""

    # ============================================
    # Login workflow
    # ============================================

    async def test_login_success(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test successful login returns tokens."""
        response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_inactive_user(
        self,
        client: AsyncClient,
        test_db_session: Any,
        test_tenant: dict[str, Any],
    ) -> None:
        """Test login fails with inactive user."""
        from src.auth.models import User
        from src.auth.utils import hash_password
        from uuid import uuid4

        user = User(
            id=uuid4(),
            tenant_id=test_tenant["id"],
            email="inactive@test.com",
            hashed_password=hash_password("password123"),
            role="member",
            is_active=False,
        )
        test_db_session.add(user)
        await test_db_session.flush()

        response = await client.post(
            "/api/v1/auth/login",
            data={"username": "inactive@test.com", "password": "password123"},
        )
        assert response.status_code == 401

    # ============================================
    # Token refresh workflow
    # ============================================

    async def test_refresh_token_success(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test token refresh returns new access token."""
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        refresh_token = login_response.json()["refresh_token"]

        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_refresh_token_reuse_revoked(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test refresh token cannot be reused after rotation (critical security feature)."""
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        refresh_token = login_response.json()["refresh_token"]

        # First use should succeed
        first_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert first_refresh.status_code == 200

        # Reuse should fail
        second_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert second_refresh.status_code == 401

    # ============================================
    # User endpoints
    # ============================================

    async def test_get_current_user(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test authenticated user can retrieve their info."""
        response = await client.get(
            "/api/v1/auth/me",
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_admin_user["email"]
        assert data["role"] == "admin"
        assert data["is_active"] is True

    # ============================================
    # User creation (RBAC critical)
    # ============================================

    async def test_create_user_admin_only(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test only admins can create users."""
        response = await client.post(
            "/api/v1/auth/users",
            headers=admin_auth_headers,
            json={"email": "newuser@test.com", "password": "securepass123"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@test.com"

    async def test_create_user_member_forbidden(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test members cannot create users."""
        response = await client.post(
            "/api/v1/auth/users",
            headers=member_auth_headers,
            json={"email": "newuser@test.com", "password": "securepass123"},
        )
        assert response.status_code == 403

    async def test_first_user_auto_admin(
        self,
        client: AsyncClient,
    ) -> None:
        """Test first user in tenant is automatically admin."""
        # Create new tenant
        tenant_response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "NewTenant",
                "owner_email": "owner@test.com",
                "owner_password": "securepass123",
            },
        )
        assert tenant_response.status_code == 201

        # Login as owner and verify they're admin
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "owner@test.com", "password": "securepass123"},
        )
        assert login_response.status_code == 200

        # Get current user to verify role
        token = login_response.json()["access_token"]
        me_response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_response.status_code == 200
        assert me_response.json()["role"] == "admin"
