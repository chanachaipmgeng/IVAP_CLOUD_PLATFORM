from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    WORKER_CONCURRENCY: int = 4
    FRAME_INTERVAL_MS: int = 33
    # Size of the shared thread pool backing asyncio.to_thread (frame capture +
    # JPEG encode + blocking inference). 0 = Python default (min(32, cpu+4)).
    # Raise it when running many camera pipelines per worker so encode/capture
    # offload doesn't starve.
    WORKER_THREAD_POOL_SIZE: int = 0
    MAX_RETRY_ATTEMPTS: int = 5
    RETRY_DELAY_SECONDS: int = 3

    DEFAULT_CONFIDENCE_THRESHOLD: float = 0.5
    DEFAULT_NMS_THRESHOLD: float = 0.4
    DATA_RETENTION_DAYS: int = 30

    MODELS_DIR: str = "/app/models_store"
    # ต้องตรงกับ API (`dataset_service`) และ volume Compose `datasets:/app/datasets`
    DATASETS_DIR: str = "/app/datasets"
    # Default YOLO nano weights (stable path so warmup + pipelines share one cache + one download)
    YOLO_CACHE_DIR: str = "/app/.cache/yolo"
    # Inference device: "cpu" or "cuda:0" (Docker Compose defaults to cpu).
    WORKER_DEVICE: str = "cuda:0"
    # Comma-separated warmup after Redis connect (run worker without Compose: still defaults both)
    WORKER_MODEL_WARMUP: str = "insightface"

    # Prometheus exporter port for worker (inference + training share port; training worker uses METRICS_PORT_TRAINING)
    METRICS_PORT: int = 9100
    METRICS_PORT_TRAINING: int = 9101
    ENABLE_METRICS_EXPORTER: bool = True

    # Shared ai-core-service (opt-in). Explicit process URLs win; else
    # AI_CORE_MGMT_URL → {mgmt}/v1/core/{gateway|face|vision|registry}.
    AI_CORE_URL: str = ""
    AI_CORE_MGMT_URL: str = ""
    AI_CORE_API_KEY: str = ""
    AI_CORE_TIMEOUT_SECONDS: float = 60.0
    # Shared ai-core-service face-inference (enroll extract).
    AI_CORE_FACE_URL: str = ""
    AI_CORE_FACE_TIMEOUT_SECONDS: float = 30.0
    # Shared ai-core-service vision-inference (YOLO detect).
    AI_CORE_VISION_URL: str = ""
    AI_CORE_VISION_TIMEOUT_SECONDS: float = 30.0
    # Shared ai-core-service model-registry (dual-write from API; worker may pull).
    AI_CORE_REGISTRY_URL: str = ""
    AI_CORE_REGISTRY_TIMEOUT_SECONDS: float = 120.0
    AI_CORE_DIRECT_FALLBACK: bool = False
    AI_CORE_TRAIN: bool = True
    AI_CORE_TRAIN_TIMEOUT_SECONDS: float = 7200.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


def get_worker_settings() -> WorkerSettings:
    return WorkerSettings()
