"""Unit tests for authentication utilities."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from jose import jwt

from src.auth.config import auth_settings
from src.auth.constants import TOKEN_TYPE_ACCESS, TOKEN_TYPE_REFRESH
from src.auth.utils import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


@pytest.mark.anyio
class TestPasswordHashing:
    """Tests for password hashing and verification."""

    def test_hash_password_creates_different_hash_on_each_call(self):
        """Hashes should be different due to random salt."""
        password = "test_password123"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2

    def test_verify_password_success(self):
        """Valid password should verify successfully."""
        password = "test_password123"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_failure_wrong_password(self):
        """Wrong password should fail verification."""
        password = "test_password123"
        hashed = hash_password(password)
        assert verify_password("wrong_password", hashed) is False

    def test_verify_password_failure_empty_password(self):
        """Empty password should fail verification."""
        hashed = hash_password("test_password123")
        assert verify_password("", hashed) is False

    def test_verify_password_case_sensitive(self):
        """Password verification should be case-sensitive."""
        password = "TestPassword123"
        hashed = hash_password(password)
        assert verify_password("testpassword123", hashed) is False


@pytest.mark.anyio
class TestTokenCreation:
    """Tests for token creation."""

    def test_create_access_token_contains_required_claims(self):
        """Access token should contain all required claims."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        token = create_access_token(user_id, tenant_id)

        decoded = jwt.decode(
            token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )

        assert decoded["sub"] == user_id
        assert decoded["tenant_id"] == str(tenant_id)
        assert decoded["type"] == TOKEN_TYPE_ACCESS
        assert "iat" in decoded
        assert "exp" in decoded
        assert "jti" not in decoded  # Access tokens shouldn't have JTI

    def test_create_refresh_token_contains_required_claims(self):
        """Refresh token should contain all required claims including JTI."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        jti = str(uuid4())
        token = create_refresh_token(user_id, tenant_id, jti)

        decoded = jwt.decode(
            token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )

        assert decoded["sub"] == user_id
        assert decoded["tenant_id"] == str(tenant_id)
        assert decoded["type"] == TOKEN_TYPE_REFRESH
        assert decoded["jti"] == jti
        assert "iat" in decoded
        assert "exp" in decoded

    def test_access_token_expiration_is_correct(self):
        """Access token expiration time should match configured duration."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        token = create_access_token(user_id, tenant_id)

        decoded = jwt.decode(
            token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )

        iat = datetime.fromtimestamp(decoded["iat"], tz=timezone.utc)
        exp = datetime.fromtimestamp(decoded["exp"], tz=timezone.utc)
        duration = (exp - iat).total_seconds() / 60

        assert abs(duration - auth_settings.access_token_expire_minutes) < 1

    def test_refresh_token_expiration_is_correct(self):
        """Refresh token expiration time should match configured duration."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        jti = str(uuid4())
        token = create_refresh_token(user_id, tenant_id, jti)

        decoded = jwt.decode(
            token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )

        iat = datetime.fromtimestamp(decoded["iat"], tz=timezone.utc)
        exp = datetime.fromtimestamp(decoded["exp"], tz=timezone.utc)
        duration = (exp - iat).total_seconds() / 60

        assert abs(duration - auth_settings.refresh_token_expire_minutes) < 1


@pytest.mark.anyio
class TestTokenDecoding:
    """Tests for token decoding and validation."""

    def test_decode_valid_access_token(self):
        """Valid access token should decode successfully."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        token = create_access_token(user_id, tenant_id)

        decoded = decode_token(token)

        assert decoded["sub"] == user_id
        assert decoded["tenant_id"] == str(tenant_id)
        assert decoded["type"] == TOKEN_TYPE_ACCESS

    def test_decode_valid_refresh_token(self):
        """Valid refresh token should decode successfully."""
        user_id = str(uuid4())
        tenant_id = uuid4()
        jti = str(uuid4())
        token = create_refresh_token(user_id, tenant_id, jti)

        decoded = decode_token(token)

        assert decoded["sub"] == user_id
        assert decoded["tenant_id"] == str(tenant_id)
        assert decoded["type"] == TOKEN_TYPE_REFRESH
        assert decoded["jti"] == jti

    def test_decode_invalid_token_raises_error(self):
        """Invalid token should raise ValueError."""
        with pytest.raises(ValueError, match="Invalid or expired token"):
            decode_token("invalid_token_string")

    def test_decode_malformed_token_raises_error(self):
        """Malformed token should raise ValueError."""
        with pytest.raises(ValueError, match="Invalid or expired token"):
            decode_token("header.invalid.signature")

    def test_decode_token_signed_with_wrong_key_raises_error(self):
        """Token signed with wrong key should raise ValueError."""
        user_id = str(uuid4())
        tenant_id = uuid4()

        # Create token with wrong secret
        from datetime import timedelta
        from src.auth.constants import TOKEN_TYPE_ACCESS

        payload = {
            "sub": user_id,
            "tenant_id": str(tenant_id),
            "type": TOKEN_TYPE_ACCESS,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        }
        wrong_token = jwt.encode(payload, "wrong_secret_key", algorithm="HS256")

        with pytest.raises(ValueError, match="Invalid or expired token"):
            decode_token(wrong_token)

    def test_decode_expired_token_raises_error(self):
        """Expired token should raise ValueError."""
        user_id = str(uuid4())
        tenant_id = uuid4()

        # Create expired token
        from datetime import timedelta
        from src.auth.constants import TOKEN_TYPE_ACCESS

        payload = {
            "sub": user_id,
            "tenant_id": str(tenant_id),
            "type": TOKEN_TYPE_ACCESS,
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp()),
        }
        expired_token = jwt.encode(
            payload, auth_settings.jwt_secret_key, algorithm=auth_settings.jwt_algorithm
        )

        with pytest.raises(ValueError, match="Invalid or expired token"):
            decode_token(expired_token)
