from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from src.auth.config import auth_settings
from src.auth.constants import TOKEN_TYPE_ACCESS, TOKEN_TYPE_REFRESH


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(subject: str, tenant_id: UUID) -> str:
    return _create_token(
        subject, tenant_id, TOKEN_TYPE_ACCESS, auth_settings.access_token_expire_minutes
    )


def create_refresh_token(subject: str, tenant_id: UUID, jti: str) -> str:
    return _create_token(
        subject,
        tenant_id,
        TOKEN_TYPE_REFRESH,
        auth_settings.refresh_token_expire_minutes,
        jti=jti,
    )


def _create_token(
    subject: str,
    tenant_id: UUID,
    token_type: str,
    expires_minutes: int,
    jti: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "tenant_id": str(tenant_id),
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if jti:
        payload["jti"] = jti
    return jwt.encode(
        payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm
    )


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc
