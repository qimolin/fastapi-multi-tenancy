from pydantic_settings import BaseSettings, SettingsConfigDict


class TenantConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


tenant_settings = TenantConfig()
