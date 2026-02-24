"""Tests for authentication router."""

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from httpx import AsyncClient
from jose import jwt

from src.auth.config import auth_settings

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
class TestAuthenticationRouter:
    """Tests for auth endpoints."""

    async def test_login_success(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test successful login."""
        response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_invalid_credentials(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test login with wrong password."""
        response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "wrongpassword"},
        )
        assert response.status_code == 401

    async def test_login_nonexistent_user(
        self,
        client: AsyncClient,
    ) -> None:
        """Test login with nonexistent email."""
        response = await client.post(
            "/api/v1/auth/login",
            data={"username": "nonexistent@example.com", "password": "password123"},
        )
        assert response.status_code == 401

    async def test_login_inactive_user(
        self,
        client: AsyncClient,
        test_db_session: Any,
        test_tenant: dict[str, Any],
    ) -> None:
        """Test login with inactive user."""
        from src.auth.models import User
        from src.auth.service import hash_password
        from uuid import uuid4

        # Create inactive user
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

    async def test_refresh_token_success(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test successful token refresh."""
        # Login first
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        refresh_token = login_response.json()["refresh_token"]

        # Refresh the token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_refresh_token_invalid(
        self,
        client: AsyncClient,
    ) -> None:
        """Test refresh with invalid token."""
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid_token"},
        )
        assert response.status_code == 401

    async def test_refresh_token_expired(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test refresh with expired token."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(test_admin_user["id"]),
            "tenant_id": str(test_admin_user["tenant_id"]),
            "type": "refresh",
            "jti": "expired-jti",
            "iat": int((now - timedelta(minutes=10)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": token},
        )
        assert response.status_code == 401

    async def test_refresh_token_reuse_revoked(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test refresh token cannot be reused after rotation."""
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        refresh_token = login_response.json()["refresh_token"]

        first_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert first_refresh.status_code == 200

        second_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert second_refresh.status_code == 401

    async def test_get_current_user(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test getting current user info."""
        response = await client.get(
            "/api/v1/auth/me",
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_admin_user["email"]
        assert data["role"] == "admin"
        assert data["is_active"] is True

    async def test_get_current_user_unauthorized(
        self,
        client: AsyncClient,
    ) -> None:
        """Test getting current user without authentication."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401

    async def test_get_current_user_invalid_token(
        self,
        client: AsyncClient,
    ) -> None:
        """Test with invalid token."""
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        assert response.status_code == 401

    async def test_get_current_user_expired_token(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test access token expiry is enforced."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(test_admin_user["id"]),
            "tenant_id": str(test_admin_user["tenant_id"]),
            "type": "access",
            "iat": int((now - timedelta(minutes=10)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

    async def test_get_current_user_with_refresh_token_rejected(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test refresh token is not accepted for /me."""
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": test_admin_user["email"], "password": "password123"},
        )
        refresh_token = login_response.json()["refresh_token"]

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        assert response.status_code == 401

    async def test_get_current_user_missing_tenant_id_claim(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test token without tenant_id is rejected."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(test_admin_user["id"]),
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

    async def test_get_current_user_invalid_tenant_id_claim(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test token with non-UUID tenant_id is rejected."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(test_admin_user["id"]),
            "tenant_id": "not-a-uuid",
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

    async def test_get_current_user_missing_sub_claim(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test token without sub is rejected."""
        now = datetime.now(timezone.utc)
        payload = {
            "tenant_id": str(test_admin_user["tenant_id"]),
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

    async def test_get_current_user_invalid_sub_claim(
        self,
        client: AsyncClient,
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test token with non-UUID sub is rejected."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "not-a-uuid",
            "tenant_id": str(test_admin_user["tenant_id"]),
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm)

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

    async def test_create_user_admin_only(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test creating a new user as admin."""
        response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": "newuser@test.com",
                "password": "securepass123",
            },
            headers=admin_auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@test.com"
        assert data["role"] == "member"  # Default role for new users

    async def test_create_user_password_too_short(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test creating a user with too-short password fails validation."""
        response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": "shortpass@test.com",
                "password": "123",
            },
            headers=admin_auth_headers,
        )
        assert response.status_code == 422

    async def test_create_user_member_forbidden(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members cannot create users."""
        response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": "newuser@test.com",
                "password": "securepass123",
            },
            headers=member_auth_headers,
        )
        assert response.status_code == 403

    async def test_create_user_unauthenticated(
        self,
        client: AsyncClient,
    ) -> None:
        """Test creating user without authentication."""
        response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": "newuser@test.com",
                "password": "securepass123",
            },
        )
        assert response.status_code == 401

    async def test_create_user_duplicate_email(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        test_admin_user: dict[str, Any],
    ) -> None:
        """Test creating user with existing email fails."""
        response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": test_admin_user["email"],
                "password": "securepass123",
            },
            headers=admin_auth_headers,
        )
        assert response.status_code == 409

    async def test_list_users_admin_only(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        test_admin_user: dict[str, Any],
        test_member_user: dict[str, Any],
    ) -> None:
        """Test listing all users in tenant as admin."""
        response = await client.get(
            "/api/v1/auth/users",
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        emails = {user["email"] for user in data}
        assert test_admin_user["email"] in emails
        assert test_member_user["email"] in emails

    async def test_list_users_member_forbidden(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members cannot list users."""
        response = await client.get(
            "/api/v1/auth/users",
            headers=member_auth_headers,
        )
        assert response.status_code == 403

    async def test_list_users_unauthenticated(
        self,
        client: AsyncClient,
    ) -> None:
        """Test listing users without authentication."""
        response = await client.get("/api/v1/auth/users")
        assert response.status_code == 401

    async def test_first_user_auto_admin(
        self,
        client: AsyncClient,
        test_db_session: Any,
    ) -> None:
        """Test that first user in new tenant automatically becomes admin."""
        from src.tenants.models import Tenant
        from uuid import uuid4

        # Create a new tenant
        new_tenant = Tenant(id=uuid4(), name="New Tenant")
        test_db_session.add(new_tenant)
        await test_db_session.flush()

        # Create first user in this tenant
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Created in test",
                "owner_email": "owner@newtenanttest.com",
                "owner_password": "password123",
            },
        )
        assert response.status_code == 201

        # Login and check role
        login_response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "owner@newtenanttest.com",
                "password": "password123",
            },
        )
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Get current user
        me_response = await client.get("/api/v1/auth/me", headers=headers)
        assert me_response.status_code == 200
        assert me_response.json()["role"] == "admin"
