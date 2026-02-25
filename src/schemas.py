from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_serializer


def datetime_to_gmt_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


class CustomModel(BaseModel):
    model_config = ConfigDict(
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
    )

    @field_serializer("*", when_used="json")
    def _serialize_datetime(self, value):
        if isinstance(value, datetime):
            return datetime_to_gmt_str(value)
        return value


class ErrorResponse(BaseModel):
    """Standardized error response schema."""

    status_code: int
    error: str
    message: str
    details: dict[str, Any] | None = None
