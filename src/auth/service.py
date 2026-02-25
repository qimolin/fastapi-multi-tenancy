from uuid import UUID, uuid4

import redis.asyncio as redis
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.config import auth_settings
from src.auth.constants import ROLE_ADMIN, ROLE_MEMBER
from src.auth.models import User
from src.auth.utils import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from src.config import settings

redis_client = redis.from_url(settings.redis_url, decode_responses=True)


async def get_user_by_id(db_session: AsyncSession, user_id: UUID) -> User | None:
    result = await db_session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(
    db_session: AsyncSession, tenant_id: UUID, email: str
) -> User | None:
    result = await db_session.execute(
        select(User).where(User.tenant_id == tenant_id, User.email == email)
    )
    return result.scalar_one_or_none()


async def get_user_by_email_global(db_session: AsyncSession, email: str) -> User | None:
    """Get user by email across all tenants (for login flow)."""
    result = await db_session.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(
    db_session: AsyncSession,
    tenant_id: UUID,
    email: str,
    password: str,
    role: str | None = None,
) -> User:
    """Create a user. If no role specified, check if first user (make admin) or default to member."""
    existing_user = await get_user_by_email_global(db_session, email)
    if existing_user:
        raise ValueError("Email already exists")

    hashed = await run_in_threadpool(hash_password, password)

    # If no role specified, check if this is the first user in the tenant
    if role is None:
        result = await db_session.execute(
            select(func.count(User.id)).where(User.tenant_id == tenant_id)
        )
        user_count = result.scalar() or 0
        role = ROLE_ADMIN if user_count == 0 else ROLE_MEMBER

    user = User(tenant_id=tenant_id, email=email, hashed_password=hashed, role=role)
    db_session.add(user)
    await db_session.flush()
    return user


async def authenticate_user(
    db_session: AsyncSession,
    tenant_id: UUID,
    email: str,
    password: str,
) -> User | None:
    user = await get_user_by_email(db_session, tenant_id, email)
    if not user or not user.is_active:
        return None
    valid = await run_in_threadpool(verify_password, password, user.hashed_password)
    if not valid:
        return None
    return user


async def authenticate_user_global(
    db_session: AsyncSession,
    email: str,
    password: str,
) -> User | None:
    """Authenticate user by email/password across all tenants (for standard login)."""
    user = await get_user_by_email_global(db_session, email)
    if not user or not user.is_active:
        return None
    valid = await run_in_threadpool(verify_password, password, user.hashed_password)
    if not valid:
        return None
    return user


async def issue_tokens(tenant_id: UUID, user_id: UUID) -> dict[str, str]:
    access_token = create_access_token(str(user_id), tenant_id)
    jti = str(uuid4())
    refresh_token = create_refresh_token(str(user_id), tenant_id, jti)

    key = f"refresh:{tenant_id}:{jti}"
    ttl_seconds = auth_settings.refresh_token_expire_minutes * 60
    await redis_client.setex(key, ttl_seconds, str(user_id))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


async def validate_refresh_token(tenant_id: UUID, jti: str) -> bool:
    key = f"refresh:{tenant_id}:{jti}"
    return await redis_client.exists(key) == 1


async def revoke_refresh_token(tenant_id: UUID, jti: str) -> None:
    key = f"refresh:{tenant_id}:{jti}"
    await redis_client.delete(key)
