from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "fastapi-multi-tenancy"
    environment: str = "development"

    database_url: str = "postgresql+asyncpg://postgres:password@db:5432/multitenancy"
    redis_url: str = "redis://redis:6379"

    audit_log_path: str = "audit.log"
    audit_log_max_bytes: int = 100 * 1024 * 1024
    audit_log_backup_count: int = 5


settings = Config()

