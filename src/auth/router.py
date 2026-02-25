from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.constants import TOKEN_TYPE_REFRESH
from src.auth.dependencies import get_current_user, require_admin
from src.auth.models import User
from src.auth.schemas import RefreshRequest, TokenPair, UserRead, UserCreate
from src.auth.service import (
    authenticate_user_global,
    create_user,
    issue_tokens,
    revoke_refresh_token,
    validate_refresh_token,
)
from src.auth.utils import decode_token
from src.audit.constants import AUDIT_STATUS_FAILURE, AUDIT_STATUS_SUCCESS
from src.audit.utils import log_audit_event
from src.database import get_db_session

router = APIRouter(prefix="/auth", tags=["auth"])

# Role-based access control examples:
# 1. Using convenience dependency (for common case - admin only):
#    @router.post("/admin/action")
#    async def admin_action(current_user=Depends(require_admin)):
#        ...
#
# 2. Using factory function (for custom roles):
#    @router.post("/member/action")
#    async def member_action(current_user=Depends(require_role("member"))):
#        ...
#
# Future: For granular permissions, extend require_role to require_permission()


@router.post("/login", response_model=TokenPair)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db_session: AsyncSession = Depends(get_db_session),
) -> TokenPair:
    user = await authenticate_user_global(
        db_session, form_data.username, form_data.password
    )
    if not user:
        log_audit_event(
            "auth.login",
            AUDIT_STATUS_FAILURE,
            details={"email": form_data.username},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )
    tokens = await issue_tokens(user.tenant_id, user.id)
    log_audit_event(
        "auth.login",
        AUDIT_STATUS_SUCCESS,
        tenant_id=str(user.tenant_id),
        actor_id=str(user.id),
    )
    return TokenPair(**tokens)


@router.post("/refresh", response_model=TokenPair)
async def refresh_tokens(payload: RefreshRequest) -> TokenPair:
    try:
        token_data = decode_token(payload.refresh_token)
    except ValueError as exc:
        log_audit_event(
            "auth.refresh", AUDIT_STATUS_FAILURE, details={"reason": "decode"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from exc

    if token_data.get("type") != TOKEN_TYPE_REFRESH:
        log_audit_event(
            "auth.refresh", AUDIT_STATUS_FAILURE, details={"reason": "type"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type"
        )

    tenant_id_str = token_data.get("tenant_id")
    if not tenant_id_str:
        log_audit_event(
            "auth.refresh", AUDIT_STATUS_FAILURE, details={"reason": "tenant_id"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )

    try:
        tenant_id = UUID(tenant_id_str)
    except ValueError as exc:
        log_audit_event(
            "auth.refresh", AUDIT_STATUS_FAILURE, details={"reason": "tenant_id"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant ID in token",
        ) from exc

    jti = token_data.get("jti")
    if not jti or not await validate_refresh_token(tenant_id, jti):
        log_audit_event(
            "auth.refresh",
            AUDIT_STATUS_FAILURE,
            tenant_id=str(tenant_id),
            details={"reason": "revoked"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked"
        )

    await revoke_refresh_token(tenant_id, jti)
    subject = token_data.get("sub")
    if not subject:
        log_audit_event(
            "auth.refresh",
            AUDIT_STATUS_FAILURE,
            tenant_id=str(tenant_id),
            details={"reason": "sub"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    tokens = await issue_tokens(tenant_id, UUID(subject))
    log_audit_event(
        "auth.refresh", AUDIT_STATUS_SUCCESS, tenant_id=str(tenant_id), actor_id=subject
    )
    return TokenPair(**tokens)


@router.get("/me", response_model=UserRead)
async def read_me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead(
        id=current_user.id,
        email=current_user.email,
        tenant_id=current_user.tenant_id,
        role=current_user.role,
        is_active=current_user.is_active,
    )


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_tenant_user(
    data: UserCreate,
    current_admin: User = Depends(require_admin),
    db_session: AsyncSession = Depends(get_db_session),
) -> UserRead:
    """Create a new user in the current tenant (admin only)."""
    admin_tenant_id = str(current_admin.tenant_id)
    admin_id = str(current_admin.id)
    try:
        user = await create_user(
            db_session,
            current_admin.tenant_id,
            data.email,
            data.password,
            role="member",  # New users created by admin are members, not admins
        )
        await db_session.commit()
    except (IntegrityError, ValueError) as exc:
        await db_session.rollback()
        log_audit_event(
            "auth.user.create",
            "failure",
            tenant_id=admin_tenant_id,
            actor_id=admin_id,
            details={"email": data.email},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists",
        ) from exc
    log_audit_event(
        "auth.user.create",
        "success",
        tenant_id=admin_tenant_id,
        actor_id=admin_id,
        target_id=str(user.id),
        details={"email": user.email},
    )
    return UserRead(
        id=user.id,
        email=user.email,
        tenant_id=user.tenant_id,
        role=user.role,
        is_active=user.is_active,
    )


@router.get("/users", response_model=list[UserRead])
async def list_tenant_users(
    current_admin: User = Depends(require_admin),
    db_session: AsyncSession = Depends(get_db_session),
) -> list[UserRead]:
    """List all users in the current tenant (admin only)."""
    result = await db_session.execute(
        select(User)
        .where(User.tenant_id == current_admin.tenant_id)
        .order_by(User.created_at.desc())
    )
    users = result.scalars().all()
    return [
        UserRead(
            id=u.id,
            email=u.email,
            tenant_id=u.tenant_id,
            role=u.role,
            is_active=u.is_active,
        )
        for u in users
    ]
