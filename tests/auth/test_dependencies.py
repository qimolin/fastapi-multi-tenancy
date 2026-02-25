"""Unit tests for authentication constants and validation logic."""

import pytest
from uuid import uuid4

from src.auth.constants import ROLE_ADMIN, ROLE_MEMBER


@pytest.mark.anyio
class TestAuthenticationConstants:
    """Tests for authentication constants."""

    def test_admin_role_constant(self):
        """Admin role constant should be defined."""
        assert ROLE_ADMIN == "admin"

    def test_member_role_constant(self):
        """Member role constant should be defined."""
        assert ROLE_MEMBER == "member"

    def test_role_constants_are_different(self):
        """Admin and member roles should be different."""
        assert ROLE_ADMIN != ROLE_MEMBER

