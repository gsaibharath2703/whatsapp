from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "IonoraConnect"
    APP_ENV: str = "local"
    APP_DEBUG: bool = True
    APP_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"

    DATABASE_URL: str
    DATABASE_URL_SYNC: str

    JWT_SECRET: str
    JWT_ACCESS_TOKEN_EXPIRES_MIN: int = 60
    JWT_REFRESH_TOKEN_EXPIRES_DAYS: int = 14
    PASSWORD_HASHER: str = "argon2"

    ENABLE_WEBHOOK_WORKER: bool = True
    ENABLE_CAMPAIGN_WORKER: bool = True
    WEBHOOK_DRAIN_INTERVAL_SEC: int = 1
    CAMPAIGN_DRAIN_INTERVAL_SEC: int = 5
    CAMPAIGN_MESSAGES_PER_LOT: int = 35

    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    STORAGE_ROOT: str = "./storage"
    PUBLIC_STORAGE_URL: str = "/storage"

    WHATSAPP_GRAPH_API_BASE: str = "https://graph.facebook.com"
    WHATSAPP_GRAPH_API_VERSION: str = "v25.0"
    WHATSAPP_ACCESS_TOKEN: str | None = None
    WHATSAPP_PHONE_NUMBER_ID: str | None = None
    WHATSAPP_BUSINESS_ACCOUNT_ID: str | None = None
    WHATSAPP_VERIFY_TOKEN: str | None = None

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
