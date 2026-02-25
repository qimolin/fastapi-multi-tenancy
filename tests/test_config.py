"""Tests for configuration and validation."""

import pytest
from pydantic import ValidationError

from src.config import Config


class TestConfigValidation:
    """Test configuration validators."""

    def test_database_url_required(self) -> None:
        """Test that database_url is required."""
        with pytest.raises(ValidationError) as exc_info:
            Config(
                database_url="",
                redis_url="redis://localhost:6379",
            )
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("database_url",) for e in errors)

    def test_redis_url_required(self) -> None:
        """Test that redis_url is required."""
        with pytest.raises(ValidationError) as exc_info:
            Config(
                database_url="postgresql://localhost/test",
                redis_url="",
            )
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("redis_url",) for e in errors)

    def test_valid_configuration(self) -> None:
        """Test that valid configuration is accepted."""
        config = Config(
            database_url="postgresql://localhost/test",
            redis_url="redis://localhost:6379",
        )
        assert config.database_url == "postgresql://localhost/test"
        assert config.redis_url == "redis://localhost:6379"

    def test_cors_origins_parsing(self) -> None:
        """Test that CORS origins are parsed correctly."""
        config = Config(
            database_url="postgresql://localhost/test",
            redis_url="redis://localhost:6379",
            cors_origins="http://localhost:3000,https://app.example.com",
        )
        assert config.cors_origins_list == [
            "http://localhost:3000",
            "https://app.example.com",
        ]

    def test_cors_origins_with_whitespace(self) -> None:
        """Test that CORS origins with whitespace are trimmed."""
        config = Config(
            database_url="postgresql://localhost/test",
            redis_url="redis://localhost:6379",
            cors_origins="http://localhost:3000 , https://app.example.com ",
        )
        assert config.cors_origins_list == [
            "http://localhost:3000",
            "https://app.example.com",
        ]

    def test_default_app_name(self) -> None:
        """Test default app name."""
        config = Config(
            database_url="postgresql://localhost/test",
            redis_url="redis://localhost:6379",
        )
        assert config.app_name == "fastapi-multi-tenancy"

    def test_environment_defaults_to_development(self) -> None:
        """Test environment defaults to development."""
        config = Config(
            database_url="postgresql://localhost/test",
            redis_url="redis://localhost:6379",
        )
        assert config.environment == "development"
