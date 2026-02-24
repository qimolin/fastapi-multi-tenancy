from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "fastapi-multi-tenancy"
    environment: str = "development"

    database_url: str = "postgresql+asyncpg://postgres:password@db:5432/multitenancy"
    redis_url: str = "redis://redis:6379"


settings = AppConfig()
