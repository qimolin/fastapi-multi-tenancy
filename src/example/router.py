"""API routes for example domain."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.dependencies import get_current_user
from src.auth.models import User
from src.audit.constants import AUDIT_STATUS_SUCCESS, AUDIT_STATUS_FAILURE
from src.audit.utils import log_audit_event
from src.database import get_db_session
from src.example import service
from src.example.schemas import PostCreate, PostUpdate, PostResponse

router = APIRouter(prefix="/posts", tags=["example"])


@router.get("/", response_model=list[PostResponse])
async def list_posts(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[PostResponse]:
    """List all posts in the tenant."""
    posts = await service.list_all(session, current_user.tenant_id)
    return [PostResponse.model_validate(post) for post in posts]


@router.post("/", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    data: PostCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PostResponse:
    """Create a new post."""
    post = await service.create(
        session, {**data.model_dump(), "tenant_id": current_user.tenant_id}
    )
    await session.commit()
    await session.refresh(post)
    log_audit_event(
        "post.create",
        AUDIT_STATUS_SUCCESS,
        tenant_id=str(current_user.tenant_id),
        actor_id=str(current_user.id),
        target_id=str(post.id),
    )
    return PostResponse.model_validate(post)


@router.get("/{post_id}", response_model=PostResponse)
async def get_post(
    post_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PostResponse:
    """Get a post by ID."""
    post = await service.get_by_id(session, post_id, current_user.tenant_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    return PostResponse.model_validate(post)


@router.put("/{post_id}", response_model=PostResponse)
async def update_post(
    post_id: UUID,
    data: PostUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PostResponse:
    """Update a post."""
    post = await service.update(
        session, post_id, current_user.tenant_id, data.model_dump(exclude_unset=True)
    )
    if not post:
        log_audit_event(
            "post.update",
            AUDIT_STATUS_FAILURE,
            tenant_id=str(current_user.tenant_id),
            actor_id=str(current_user.id),
            target_id=str(post_id),
            details={"reason": "not_found"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    await session.commit()
    await session.refresh(post)
    log_audit_event(
        "post.update",
        AUDIT_STATUS_SUCCESS,
        tenant_id=str(current_user.tenant_id),
        actor_id=str(current_user.id),
        target_id=str(post.id),
    )
    return PostResponse.model_validate(post)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete a post."""
    if not await service.delete(session, post_id, current_user.tenant_id):
        log_audit_event(
            "post.delete",
            AUDIT_STATUS_FAILURE,
            tenant_id=str(current_user.tenant_id),
            actor_id=str(current_user.id),
            target_id=str(post_id),
            details={"reason": "not_found"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    await session.commit()
    log_audit_event(
        "post.delete",
        AUDIT_STATUS_SUCCESS,
        tenant_id=str(current_user.tenant_id),
        actor_id=str(current_user.id),
        target_id=str(post_id),
    )
