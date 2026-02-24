from uuid import UUID

from pydantic import EmailStr, Field

from src.schemas import CustomModel


class UserRead(CustomModel):
    id: UUID
    email: EmailStr
    tenant_id: UUID
    role: str
    is_active: bool


class UserCreate(CustomModel):
    email: EmailStr
    password: str = Field(min_length=8)


class TokenPair(CustomModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(CustomModel):
    refresh_token: str = Field(min_length=1)
