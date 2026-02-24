"""Business logic for example domain."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.example.models import Post


async def list_all(session: AsyncSession, tenant_id: UUID) -> list[Post]:
    """List all posts for a specific tenant."""
    result = await session.execute(
        select(Post)
        .where(Post.tenant_id == tenant_id)
        .order_by(Post.created_at.desc())
    )
    return list(result.scalars().all())


async def get_by_id(session: AsyncSession, post_id: UUID, tenant_id: UUID) -> Post | None:
    """Get a post by ID, filtered by tenant."""
    result = await session.execute(
        select(Post)
        .where(Post.id == post_id)
        .where(Post.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def create(session: AsyncSession, data: dict[str, Any]) -> Post:
    """Create a new post."""
    post = Post(**data)
    session.add(post)
    await session.flush()
    return post


async def update(session: AsyncSession, post_id: UUID, tenant_id: UUID, data: dict[str, Any]) -> Post | None:
    """Update a post."""
    post = await get_by_id(session, post_id, tenant_id)
    if not post:
        return None
    for key, value in data.items():
        if value is not None and hasattr(post, key):
            setattr(post, key, value)
    await session.flush()
    return post


async def delete(session: AsyncSession, post_id: UUID, tenant_id: UUID) -> bool:
    """Delete a post."""
    post = await get_by_id(session, post_id, tenant_id)
    if not post:
        return False
    await session.delete(post)
    await session.flush()
    return True
