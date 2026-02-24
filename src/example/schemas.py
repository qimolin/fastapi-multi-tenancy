"""Pydantic schemas for example domain."""

from uuid import UUID
from datetime import datetime

from pydantic import Field

from src.schemas import CustomModel


class PostCreate(CustomModel):
    """Post creation request."""

    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)


class PostUpdate(CustomModel):
    """Post update request."""

    title: str | None = Field(None, min_length=1, max_length=255)
    content: str | None = Field(None, min_length=1)


class PostResponse(CustomModel):
    """Serialized Post."""

    id: UUID
    tenant_id: UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
