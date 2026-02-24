from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.service import create_user
from src.database import get_db_session
from src.audit.constants import AUDIT_STATUS_FAILURE, AUDIT_STATUS_SUCCESS
from src.audit.utils import log_audit_event
from src.tenants.schemas import TenantCreate, TenantRead
from src.tenants.service import create_tenant

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post(
    "",
    response_model=TenantRead,
    status_code=status.HTTP_201_CREATED,
    description="Create a tenant and owner user",
)
async def create_tenant_with_owner(
    payload: TenantCreate,
    db_session: AsyncSession = Depends(get_db_session),
) -> TenantRead:
    try:
        tenant = await create_tenant(db_session, payload.name)
        await db_session.execute(
            text("select set_config('app.tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant.id)},
        )
        await create_user(
            db_session,
            tenant_id=tenant.id,
            email=payload.owner_email,
            password=payload.owner_password,
        )
        await db_session.commit()
    except (IntegrityError, ValueError) as exc:
        await db_session.rollback()
        log_audit_event(
            "tenant.create",
            AUDIT_STATUS_FAILURE,
            details={"name": payload.name, "owner_email": payload.owner_email},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tenant or owner already exists",
        ) from exc
    log_audit_event(
        "tenant.create",
        AUDIT_STATUS_SUCCESS,
        tenant_id=str(tenant.id),
        details={"name": tenant.name, "owner_email": payload.owner_email},
    )
    return TenantRead(id=tenant.id, name=tenant.name)
