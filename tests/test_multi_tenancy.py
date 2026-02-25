"""Comprehensive tests for multi-tenancy isolation.

These tests verify that data is properly isolated between tenants and that
users cannot access data from other tenants.
"""

from typing import Any

import pytest
from httpx import AsyncClient
from uuid import uuid4

pytestmark = pytest.mark.integration


@pytest.mark.anyio
class TestMultiTenancyIsolation:
    """Tests for multi-tenant data isolation."""

    async def test_users_cannot_see_other_tenant_posts(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
        test_tenant: dict[str, Any],
    ) -> None:
        """Test that users cannot see posts from other tenants."""
        # Create posts in first tenant
        response1 = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Tenant 1 Post A",
                "content": "Content A",
            },
            headers=admin_auth_headers,
        )
        assert response1.status_code == 201
        post1_id = response1.json()["id"]

        response2 = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Tenant 1 Post B",
                "content": "Content B",
            },
            headers=admin_auth_headers,
        )
        assert response2.status_code == 201

        # Create second tenant with user
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password

        tenant2 = Tenant(id=uuid4(), name="Second Tenant")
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

        # Login as second tenant user
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "user2@test.com", "password": "password123"},
        )
        tenant2_headers = {
            "Authorization": f"Bearer {login_response.json()['access_token']}"
        }

        # Second tenant user should see empty list
        list_response = await client.get("/api/v1/posts/", headers=tenant2_headers)
        assert list_response.status_code == 200
        assert len(list_response.json()) == 0

        # Second tenant user should not be able to access first tenant's post
        get_response = await client.get(
            f"/api/v1/posts/{post1_id}", headers=tenant2_headers
        )
        assert get_response.status_code == 404

    async def test_users_cannot_update_other_tenant_posts(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test that users cannot update posts from other tenants."""
        # Create post in first tenant
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Original Title",
                "content": "Original Content",
            },
            headers=admin_auth_headers,
        )
        assert create_response.status_code == 201
        post_id = create_response.json()["id"]

        # Create second tenant with user
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password

        tenant2 = Tenant(id=uuid4(), name="Update Tenant")
        test_db_session.add(tenant2)
        await test_db_session.flush()

        user2 = User(
            id=uuid4(),
            tenant_id=tenant2.id,
            email="updater@test.com",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        )
        test_db_session.add(user2)
        await test_db_session.commit()

        # Login as second tenant user
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "updater@test.com", "password": "password123"},
        )
        tenant2_headers = {
            "Authorization": f"Bearer {login_response.json()['access_token']}"
        }

        # Attempt to update first tenant's post should fail
        update_response = await client.put(
            f"/api/v1/posts/{post_id}",
            json={"title": "Hacked Title"},
            headers=tenant2_headers,
        )
        assert update_response.status_code == 404

        # Verify original post unchanged
        get_response = await client.get(
            f"/api/v1/posts/{post_id}", headers=admin_auth_headers
        )
        assert get_response.status_code == 200
        assert get_response.json()["title"] == "Original Title"

    async def test_users_cannot_delete_other_tenant_posts(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test that users cannot delete posts from other tenants."""
        # Create post in first tenant
        create_response = await client.post(
            "/api/v1/posts/",
            json={
                "title": "Protected Post",
                "content": "Should not be deleted",
            },
            headers=admin_auth_headers,
        )
        assert create_response.status_code == 201
        post_id = create_response.json()["id"]

        # Create second tenant with user
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password

        tenant2 = Tenant(id=uuid4(), name="Deleter Tenant")
        test_db_session.add(tenant2)
        await test_db_session.flush()

        user2 = User(
            id=uuid4(),
            tenant_id=tenant2.id,
            email="deleter@test.com",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        )
        test_db_session.add(user2)
        await test_db_session.commit()

        # Login as second tenant user
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "deleter@test.com", "password": "password123"},
        )
        tenant2_headers = {
            "Authorization": f"Bearer {login_response.json()['access_token']}"
        }

        # Attempt to delete first tenant's post should fail
        delete_response = await client.delete(
            f"/api/v1/posts/{post_id}", headers=tenant2_headers
        )
        assert delete_response.status_code == 404

        # Verify post still exists
        get_response = await client.get(
            f"/api/v1/posts/{post_id}", headers=admin_auth_headers
        )
        assert get_response.status_code == 200

    async def test_multiple_tenants_can_have_posts_simultaneously(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test that multiple tenants can each have their own posts."""
        # Create posts in first tenant
        response1 = await client.post(
            "/api/v1/posts/",
            json={"title": "Tenant 1 Post", "content": "Content 1"},
            headers=admin_auth_headers,
        )
        assert response1.status_code == 201

        # Create second tenant
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password

        tenant2 = Tenant(id=uuid4(), name="Concurrent Tenant")
        test_db_session.add(tenant2)
        await test_db_session.flush()

        user2 = User(
            id=uuid4(),
            tenant_id=tenant2.id,
            email="concurrent@test.com",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        )
        test_db_session.add(user2)
        await test_db_session.commit()

        # Login and create posts in second tenant
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "concurrent@test.com", "password": "password123"},
        )
        tenant2_headers = {
            "Authorization": f"Bearer {login_response.json()['access_token']}"
        }

        response2 = await client.post(
            "/api/v1/posts/",
            json={"title": "Tenant 2 Post A", "content": "Content 2A"},
            headers=tenant2_headers,
        )
        assert response2.status_code == 201

        response3 = await client.post(
            "/api/v1/posts/",
            json={"title": "Tenant 2 Post B", "content": "Content 2B"},
            headers=tenant2_headers,
        )
        assert response3.status_code == 201

        # Verify first tenant sees only 1 post
        list1 = await client.get("/api/v1/posts/", headers=admin_auth_headers)
        assert len(list1.json()) == 1
        assert list1.json()[0]["title"] == "Tenant 1 Post"

        # Verify second tenant sees only 2 posts
        list2 = await client.get("/api/v1/posts/", headers=tenant2_headers)
        assert len(list2.json()) == 2
        titles = {post["title"] for post in list2.json()}
        assert titles == {"Tenant 2 Post A", "Tenant 2 Post B"}

    async def test_users_list_shows_only_same_tenant_users(
        self,
        client: AsyncClient,
        test_db_session: Any,
        admin_auth_headers: dict[str, str],
    ) -> None:
        """Test that user list endpoints only show users from same tenant."""
        # Create second tenant with user
        from src.tenants.models import Tenant
        from src.auth.models import User
        from src.auth.service import hash_password

        tenant2 = Tenant(id=uuid4(), name="Other Tenant")
        test_db_session.add(tenant2)
        await test_db_session.flush()

        user2 = User(
            id=uuid4(),
            tenant_id=tenant2.id,
            email="other@test.com",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        )
        test_db_session.add(user2)
        await test_db_session.commit()

        # First tenant admin lists users
        response1 = await client.get("/api/v1/auth/users", headers=admin_auth_headers)
        assert response1.status_code == 200
        users1 = response1.json()

        # Should only see users from first tenant
        assert len(users1) == 1
        assert all(user["email"] != "other@test.com" for user in users1)

        # Login as second tenant admin
        login_response = await client.post(
            "/api/v1/auth/login",
            data={"username": "other@test.com", "password": "password123"},
        )
        tenant2_headers = {
            "Authorization": f"Bearer {login_response.json()['access_token']}"
        }

        # Second tenant admin lists users
        response2 = await client.get("/api/v1/auth/users", headers=tenant2_headers)
        assert response2.status_code == 200
        users2 = response2.json()

        # Should only see users from second tenant
        assert len(users2) == 1
        assert users2[0]["email"] == "other@test.com"
