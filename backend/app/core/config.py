import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AI Camera Vision Platform"
    DEBUG: bool = False

    # Deployment environment. Strict secret/config checks below are enforced
    # only when this is "production", so dev and tests keep their convenient
    # defaults. Set ENVIRONMENT=production in real deployments.
    ENVIRONMENT: str = "development"

    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Rate limiting ──
    # Shared storage so per-IP/per-user limits hold across multiple API replicas.
    # Empty → fall back to REDIS_URL. Set to "memory://" to force in-memory
    # (single-process only, e.g. unit tests).
    RATELIMIT_STORAGE_URI: str = ""
    # If the limiter backend (Redis) is unreachable, fail open instead of 500.
    RATELIMIT_IN_MEMORY_FALLBACK: bool = True
    """Max seconds API waits for worker playground result (shared Redis + playground volume)."""
    PLAYGROUND_JOB_TIMEOUT_SEC: float = 120.0

    # ต้องตรงกับ worker ``MODELS_DIR`` / compose mount ``./models:/app/models_store``
    MODELS_DIR: str = "/app/models_store"

    # SQL echo logs statements + bound parameters (PII) — keep off outside local
    # debugging. Decoupled from DEBUG so a DEBUG dev/staging box doesn't dump PII.
    SQL_ECHO: bool = False

    # Upload size caps (MB). Enforced per-category in app/utils/upload_validation.py;
    # nginx client_max_body_size is the coarse transport limit above these.
    MAX_UPLOAD_IMAGE_MB: int = 10
    MAX_UPLOAD_AUDIO_MB: int = 5
    MAX_UPLOAD_VIDEO_MB: int = 512

    # Primary media store (app/services/media_storage.py). "local" = disk volumes
    # served by StaticFiles (default); "s3" = S3-compatible object store (MinIO/
    # AWS) with presigned GET URLs — needed for multi-node API. Separate from the
    # outbound INTEGRATION_S3_* delivery feature.
    MEDIA_STORAGE_BACKEND: str = "local"
    MEDIA_S3_BUCKET: str = ""
    MEDIA_S3_ENDPOINT: str = ""  # MinIO/custom endpoint; empty = AWS
    MEDIA_S3_PREFIX: str = "media"  # key prefix inside the bucket
    MEDIA_S3_PRESIGN_TTL_SECONDS: int = 3600

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    # JWT signing-key rotation (see app/core/jwt_keys.py). JWT_SIGNING_KEYS is a
    # JSON object {kid: secret} of rotation keys; SECRET_KEY is always available
    # under kid "default". JWT_ACTIVE_KID picks which key signs new tokens (empty
    # = "default"). Leave both unset for single-key behaviour.
    JWT_SIGNING_KEYS: str = ""
    JWT_ACTIVE_KID: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SESSION_IDLE_TIMEOUT_MINUTES: int = 15
    SESSION_IDLE_WARNING_LEAD_MINUTES: int = 1

    # Account lockout: หลัง login ผิดครบ N ครั้งในหน้าต่างเวลา จะล็อกชั่วคราว
    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_FAILED_WINDOW_MINUTES: int = 15
    LOGIN_LOCKOUT_MINUTES: int = 15

    # Deploy-wide MFA enrollment floor: comma-separated role codes that MUST have
    # TOTP enabled (e.g. "superadmin,company_admin"). Empty = no platform floor.
    # A tenant may raise this further via company_settings.security_policy, but
    # never below the floor. See app/services/mfa_policy_service.py.
    MFA_REQUIRED_ROLES: str = ""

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

    # Shared ai-core-service (opt-in). Explicit process URLs win; else
    # AI_CORE_MGMT_URL → {mgmt}/v1/core/{gateway|face|vision|registry}.
    # All process flags also require AI_CORE_API_KEY.
    AI_CORE_URL: str = ""
    AI_CORE_MGMT_URL: str = ""
    AI_CORE_API_KEY: str = ""
    AI_CORE_TIMEOUT_SECONDS: float = 60.0
    # Shared ai-core-service face-inference (apps/face :8089).
    AI_CORE_FACE_URL: str = ""
    AI_CORE_FACE_TIMEOUT_SECONDS: float = 30.0
    # Shared ai-core-service vision-inference (apps/vision :8090).
    AI_CORE_VISION_URL: str = ""
    AI_CORE_VISION_TIMEOUT_SECONDS: float = 30.0
    # Shared ai-core-service model-registry (apps/registry :8091).
    # Tenant Postgres remains catalog SoT; flag enables dual-write of weights.
    AI_CORE_REGISTRY_URL: str = ""
    AI_CORE_REGISTRY_TIMEOUT_SECONDS: float = 120.0
    # Fail closed while core is on. true = local-dev InsightFace / YOLO fallback.
    AI_CORE_DIRECT_FALLBACK: bool = False
    # When registry cutover is on, hand YOLO train jobs to core. false = local-dev.
    AI_CORE_TRAIN: bool = True
    AI_CORE_TRAIN_TIMEOUT_SECONDS: float = 7200.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _load_file_secrets(cls, data: Any) -> Any:
        """Docker/K8s secrets convention: for any field FOO, a ``FOO_FILE`` env
        var pointing at a file injects that file's (stripped) contents as FOO —
        so secrets are mounted as files, never baked into the image or env. A
        directly-set ``FOO`` env var still wins; the dev ``.env`` path is intact.
        """
        if not isinstance(data, dict):
            return data
        for env_key, path in os.environ.items():
            if not env_key.endswith("_FILE"):
                continue
            field = env_key[:-5]
            if field not in cls.model_fields:
                continue
            if field in data or field in os.environ:
                continue  # explicit value / direct env var takes precedence
            try:
                data[field] = Path(path).read_text(encoding="utf-8").strip()
            except OSError:
                continue
        return data

    @model_validator(mode="after")
    def _enforce_production_hardening(self) -> "Settings":
        """Fail fast on insecure config when ENVIRONMENT=production.

        Catches the classic deploy footgun — shipping with the placeholder
        SECRET_KEY, DEBUG left on, or localhost CORS — at startup instead of
        leaving it to be discovered as a security incident. No-op for dev/test.
        """
        if self.ENVIRONMENT.strip().lower() != "production":
            return self

        problems: list[str] = []

        weak_secrets = {
            "",
            "change-me",
            "changeme",
            "secret",
            "test",
            "test-secret-key",
            "generate-a-strong-random-key",
        }
        if self.SECRET_KEY.strip().lower() in weak_secrets or len(self.SECRET_KEY) < 32:
            problems.append(
                "SECRET_KEY must be a strong, non-default value (>= 32 chars) in production"
            )
        # Rotation keys get the same strength check + a resolvable active kid, so
        # a fat-fingered rotation fails at startup rather than minting weakly
        # signed tokens.
        try:
            import json as _json

            rotation_keys = (
                _json.loads(self.JWT_SIGNING_KEYS)
                if self.JWT_SIGNING_KEYS.strip()
                else {}
            )
        except ValueError:
            rotation_keys = None
            problems.append("JWT_SIGNING_KEYS must be valid JSON ({kid: secret})")
        if isinstance(rotation_keys, dict):
            for kid, secret in rotation_keys.items():
                if not isinstance(secret, str) or len(secret) < 32:
                    problems.append(
                        f"JWT signing key '{kid}' must be >= 32 chars in production"
                    )
            active = self.JWT_ACTIVE_KID.strip()
            if active and active != "default" and active not in rotation_keys:
                problems.append(
                    f"JWT_ACTIVE_KID '{active}' has no matching key in JWT_SIGNING_KEYS"
                )
        if self.DEBUG:
            problems.append("DEBUG must be false in production")
        if any("localhost" in o or "127.0.0.1" in o for o in self.CORS_ORIGINS):
            problems.append("CORS_ORIGINS must not include localhost in production")

        if problems:
            raise ValueError(
                "Insecure production configuration:\n  - " + "\n  - ".join(problems)
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
