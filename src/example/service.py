"""Business logic for example domain."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.example.models import Post


async def list_all(session: AsyncSession) -> list[Post]:
    """List all posts (tenant-scoped via RLS)."""
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))
    return list(result.scalars().all())


async def get_by_id(session: AsyncSession, post_id: UUID) -> Post | None:
    """Get a post by ID (tenant-scoped via RLS)."""
    return await session.get(Post, post_id)


async def create(session: AsyncSession, data: dict[str, Any]) -> Post:
    """Create a new post."""
    post = Post(**data)
    session.add(post)
    await session.flush()
    return post


async def update(session: AsyncSession, post_id: UUID, data: dict[str, Any]) -> Post | None:
    """Update a post."""
    post = await get_by_id(session, post_id)
    if not post:
        return None
    for key, value in data.items():
        if value is not None and hasattr(post, key):
            setattr(post, key, value)
    await session.flush()
    return post


async def delete(session: AsyncSession, post_id: UUID) -> bool:
    """Delete a post."""
    post = await get_by_id(session, post_id)
    if not post:
        return False
    await session.delete(post)
    await session.flush()
    return True
