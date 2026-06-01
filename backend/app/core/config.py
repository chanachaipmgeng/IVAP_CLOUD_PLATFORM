from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AI Camera Vision Platform"
    DEBUG: bool = False

    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    """Max seconds API waits for worker playground result (shared Redis + playground volume)."""
    PLAYGROUND_JOB_TIMEOUT_SEC: float = 120.0

    # ต้องตรงกับ worker ``MODELS_DIR`` / compose mount ``./models:/app/models_store``
    MODELS_DIR: str = "/app/models_store"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SESSION_IDLE_TIMEOUT_MINUTES: int = 15
    SESSION_IDLE_WARNING_LEAD_MINUTES: int = 1

    # TTL วินาทีสำหรับแคช Redis ของ get_current_user (0 = ปิดแคช)
    CURRENT_USER_CACHE_TTL_SECONDS: int = 120

    # TTL แคช Redis ของ GET /dashboard/aggregates (0 = ปิด)
    DASHBOARD_AGGREGATES_CACHE_TTL_SECONDS: int = 30

    # TTL แคช Redis ของ GET /dashboard/spatial-heatmap และ /dwell-time (0 = ปิด)
    # Spatial heatmap ใช้ jsonb_array_elements ซึ่งหนัก จึงห่อด้วยแคชสั้น 60 วินาที
    SPATIAL_HEATMAP_CACHE_TTL_SECONDS: int = 60

    CORS_ORIGINS: list[str] = [
        "http://localhost:4200",
        "http://localhost:4201",
    ]

    # Optional platform SMTP (used when tenant enables email in notification_channels.email)
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
