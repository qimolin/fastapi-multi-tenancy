from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
    text,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from src.auth.constants import ROLE_ADMIN, ROLE_MEMBER
from src.models import Base


class User(Base):
    __tablename__ = "user"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email"),
        CheckConstraint(
            f"role IN ('{ROLE_ADMIN}', '{ROLE_MEMBER}')", name="user_role_check"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tenant.id", ondelete="CASCADE"),
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(
        String(20), server_default=ROLE_MEMBER, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# Future RBAC extension:
# For more fine-grained permission models, consider:
# 1. Create a Role table with metadata
# 2. Create a Permission table (invite_users, delete_users, etc.)
# 3. Use a UserRole join table instead of role string field
# 4. Check permissions in dependencies:
#    async def require_permission(permission: str):
#        async def check(current_user=Depends(get_current_user)):
#            # Query user's permissions and validate
#        return check
