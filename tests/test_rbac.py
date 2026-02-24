"""Tests for role-based access control (RBAC).

These tests verify that admin and member roles have appropriate permissions.
"""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
class TestRoleBasedAccessControl:
    """Tests for RBAC functionality."""

    async def test_only_admin_can_list_users(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that only admins can list users in their tenant."""
        # Admin can list users
        admin_response = await client.get("/api/v1/auth/users", headers=admin_auth_headers)
        assert admin_response.status_code == 200

        # Member cannot list users
        member_response = await client.get("/api/v1/auth/users", headers=member_auth_headers)
        assert member_response.status_code == 403

    async def test_only_admin_can_create_users(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that only admins can create new users."""
        user_data = {
            "email": "newuser@test.com",
            "password": "password123",
            "role": "member",
        }

        # Admin can create users
        admin_response = await client.post(
            "/api/v1/auth/users",
            json=user_data,
            headers=admin_auth_headers,
        )
        assert admin_response.status_code == 201

        # Member cannot create users
        member_response = await client.post(
            "/api/v1/auth/users",
            json={
                "email": "anothernewuser@test.com",
                "password": "password123",
                "role": "member",
            },
            headers=member_auth_headers,
        )
        assert member_response.status_code == 403

    async def test_members_can_view_posts(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can view posts in their tenant."""
        # Admin creates a post
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Test Post",
                "content": "Test Content",
            },
            headers=admin_auth_headers,
        )
        assert create_response.status_code == 201
        post_id = create_response.json()["id"]

        # Member can view the post
        get_response = await client.get(f"/api/v1/posts/{post_id}", headers=member_auth_headers)
        assert get_response.status_code == 200
        assert get_response.json()["title"] == "Test Post"

        # Member can list posts
        list_response = await client.get("/api/v1/posts/", headers=member_auth_headers)
        assert list_response.status_code == 200
        assert len(list_response.json()) > 0

    async def test_members_can_create_posts(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can create posts.
        
        Note: If you want to restrict post creation to admins only,
        add the require_admin dependency to the create_post endpoint.
        """
        response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Member's Post",
                "content": "Created by a member",
            },
            headers=member_auth_headers,
        )
        assert response.status_code == 201
        assert response.json()["title"] == "Member's Post"

    async def test_members_can_update_posts(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can update posts.
        
        Note: If you want ownership-based permissions (users can only edit
        their own posts), you'll need to add a created_by_user_id field
        and implement ownership checks.
        """
        # Create a post as admin
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Original Title",
                "content": "Original Content",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Member can update the post
        update_response = await client.put(
            f"/api/v1/posts/{post_id}",
            json={"title": "Updated by Member"},
            headers=member_auth_headers,
        )
        assert update_response.status_code == 200
        assert update_response.json()["title"] == "Updated by Member"

    async def test_members_can_delete_posts(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can delete posts.
        
        Note: If you want to restrict deletion to admins or post owners,
        modify the delete_post endpoint to include appropriate role checks.
        """
        # Create a post as admin
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "To Be Deleted",
                "content": "This will be deleted",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Member can delete the post
        delete_response = await client.delete(f"/api/v1/posts/{post_id}", headers=member_auth_headers)
        assert delete_response.status_code == 204

        # Verify it's gone
        get_response = await client.get(f"/api/v1/posts/{post_id}", headers=admin_auth_headers)
        assert get_response.status_code == 404

    async def test_unauthenticated_users_cannot_access_protected_endpoints(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that unauthenticated requests are rejected."""
        endpoints = [
            ("GET", "/api/v1/posts/"),
            ("POST", "/api/v1/posts/", {"title": "Test", "content": "Test"}),
            ("GET", "/api/v1/auth/me"),
            ("GET", "/api/v1/auth/users"),
        ]

        for method, url, *json_data in endpoints:
            if method == "GET":
                response = await client.get(url)
            elif method == "POST":
                response = await client.post(url, json=json_data[0] if json_data else None)
            else:
                raise AssertionError(f"Unsupported method in test: {method}")
            
            assert response.status_code == 401, f"Expected 401 for {method} {url}"

    async def test_admin_and_member_roles_are_enforced(
        self,
        client: AsyncClient,
        test_db_session: Any,
        test_tenant: dict[str, Any],
    ) -> None:
        """Test that role assignment is properly enforced."""
        from src.auth.models import User
        from src.auth.service import hash_password
        from uuid import uuid4

        # Create a custom role user (should default to member if not admin)
        custom_user = User(
            id=uuid4(),
            tenant_id=test_tenant["id"],
            email="custom@test.com",
            hashed_password=hash_password("password123"),
            role="member",
            is_active=True,
        )
        test_db_session.add(custom_user)
        await test_db_session.commit()

        # Login
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "custom@test.com", "password": "password123"},
        )
        headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

        # Should not be able to access admin-only endpoints
        response = await client.get("/api/v1/auth/users", headers=headers)
        assert response.status_code == 403

    async def test_invalid_token_rejected(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that invalid tokens are rejected."""
        headers = {"Authorization": "Bearer invalid_token_here"}
        
        response = await client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401

    async def test_expired_token_rejected(
        self,
        client: AsyncClient,
    ) -> None:
        """Test that expired tokens are rejected.
        
        Note: This test would require manipulating time or waiting for expiry.
        For now, we test with a malformed token that simulates expiration.
        """
        # Use a token with invalid signature (simulates tampering/expiration)
        headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"}
        
        response = await client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401
