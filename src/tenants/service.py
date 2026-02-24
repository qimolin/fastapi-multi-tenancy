from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.tenants.models import Tenant


async def create_tenant(db_session: AsyncSession, name: str) -> Tenant:
    tenant = Tenant(name=name)
    db_session.add(tenant)
    await db_session.flush()
    return tenant


async def get_tenant_by_id(db_session: AsyncSession, tenant_id: UUID):
    result = await db_session.execute(select(Tenant).where(Tenant.id == tenant_id))
    return result.scalar_one_or_none()
