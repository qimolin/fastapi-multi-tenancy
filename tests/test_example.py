"""Tests for example domain."""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
class TestExampleDomain:
    """Tests for example domain endpoints."""

    async def test_create_post_authenticated(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test creating a post when authenticated."""
        response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Test Post",
                "content": "This is a test post.",
            },
            headers=admin_auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Test Post"
        assert data["content"] == "This is a test post."
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    async def test_create_post_unauthenticated(
        self,
        client: AsyncClient,
    ) -> None:
        """Test creating a post without authentication fails."""
        response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Test Post",
                "content": "This is a test post.",
            },
        )
        assert response.status_code == 401

    async def test_list_posts_authenticated(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test listing posts when authenticated."""
        # Create a post
        await client.post(
            "/api/v1/posts/",
            json={
                "title": "Post 1",
                "content": "Content 1",
            },
            headers=admin_auth_headers,
        )

        await client.post(
            "/api/v1/posts/",
            json={
                "title": "Post 2",
                "content": "Content 2",
            },
            headers=admin_auth_headers,
        )

        # List posts
        response = await client.get(
            "/api/v1/posts/",
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["title"] == "Post 2"  # Most recent first
        assert data[1]["title"] == "Post 1"

    async def test_get_post_by_id(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test getting a specific post by ID."""
        # Create a post
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Specific Post",
                "content": "Specific content",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Get the post
        response = await client.get(
            f"/api/v1/posts/{post_id}",
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == post_id
        assert data["title"] == "Specific Post"
        assert data["content"] == "Specific content"

    async def test_get_nonexistent_post(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test getting a nonexistent post returns 404."""
        from uuid import uuid4

        response = await client.get(
            f"/api/v1/posts/{uuid4()}",
            headers=admin_auth_headers,
        )
        assert response.status_code == 404

    async def test_update_post(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test updating a post."""
        # Create a post
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Original Title",
                "content": "Original content",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Update the post
        response = await client.put(
            f"/api/v1/posts/{post_id}",
            json={
                "title": "Updated Title",
            },
            headers=admin_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Updated Title"
        assert data["content"] == "Original content"

    async def test_delete_post(
        self,
        client: AsyncClient,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test deleting a post."""
        # Create a post
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "To Delete",
                "content": "This will be deleted",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Delete the post
        response = await client.delete(
            f"/api/v1/posts/{post_id}",
            headers=admin_auth_headers,
        )
        assert response.status_code == 204

        # Verify it's deleted
        response = await client.get(
            f"/api/v1/posts/{post_id}",
            headers=admin_auth_headers,
        )
        assert response.status_code == 404

    async def test_tenant_isolation(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
        test_tenant: dict[str, Any],
    ) -> None:
        """Test that posts are isolated per tenant.
        
        This is handled by PostgreSQL RLS policies at the database level.
        The app layer also enforces this via tenant_id in the session.
        """
        # Create a post as admin in first tenant
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Tenant 1 post",
                "content": "Only visible in tenant 1",
            },
            headers=admin_auth_headers,
        )
        post_id = create_response.json()["id"]

        # Create a second tenant and user
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password
        from uuid import uuid4

        tenant2 = Tenant(
            id=uuid4(),
            name="Test Tenant 2",
        )
        test_db_session.add(tenant2)
        await test_db_session.flush()

        user2 = User(
            id=uuid4(),
            tenant_id=tenant2.id,
            email="user2@test.com",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        )
        test_db_session.add(user2)
        await test_db_session.commit()

        # Login as second user
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "user2@test.com", "password": "password123"},
        )
        other_headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

        # Second user should NOT see first tenant's post
        response = await client.get(
            f"/api/v1/posts/{post_id}",
            headers=other_headers,
        )
        assert response.status_code == 404

    async def test_member_can_list_and_view_posts(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can view posts (read access)."""
        # Admin creates a post
        await client.post(
            "/api/v1/posts/",
            json={
                "title": "Admin Post",
                "content": "Created by admin",
            },
            headers=admin_auth_headers,
        )

        # Member can list posts
        response = await client.get(
            "/api/v1/posts/",
            headers=member_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0

    async def test_member_can_create_posts(
        self,
        client: AsyncClient,
        member_auth_headers: dict[str, str],
    ) -> None:
        """Test that members can create posts.
        
        Note: Current implementation allows all authenticated users to create posts.
        To restrict to admin-only, add @require_admin() dependency in router.
        """
        response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Member Post",
                "content": "Created by member",
            },
            headers=member_auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Member Post"
