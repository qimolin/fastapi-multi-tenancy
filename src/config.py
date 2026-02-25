from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "fastapi-multi-tenancy"
    environment: str = "development"

    database_url: str
    redis_url: str

    audit_log_path: str = "audit.log"
    audit_log_max_bytes: int = 100 * 1024 * 1024
    audit_log_backup_count: int = 5

    # CORS origins separated by comma (e.g. "http://localhost:3000,https://app.example.com")
    cors_origins: str = "http://localhost:3000,http://localhost:8000"

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure database URL is not empty."""
        if not v:
            raise ValueError("database_url is required")
        return v

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, v: str) -> str:
        """Ensure Redis URL is not empty."""
        if not v:
            raise ValueError("redis_url is required")
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Config()  # type: ignore
