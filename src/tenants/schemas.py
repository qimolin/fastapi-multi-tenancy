from uuid import UUID

from pydantic import EmailStr, Field

from src.schemas import CustomModel


class TenantCreate(CustomModel):
    name: str = Field(min_length=1, max_length=200)
    owner_email: EmailStr
    owner_password: str = Field(min_length=8, max_length=128)


class TenantRead(CustomModel):
    id: UUID
    name: str
