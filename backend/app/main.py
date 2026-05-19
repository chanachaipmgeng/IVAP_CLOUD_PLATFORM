import asyncio
import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.limiter import limiter
from app.middlewares import (
    RequestIDMiddleware,
    StructuredLoggingMiddleware,
    APIHeadersMiddleware,
    SecurityHeadersMiddleware,
)
from app.services.event_consumer import (
    start_event_background_tasks,
    start_event_background_tasks_kafka,
)
from app.services.data_cleanup import start_data_cleanup_task
from app.services.events_partition_maintenance import start_events_partition_maintenance
from app.services.heatmap_mv_refresh import start_heatmap_mv_refresh
from app.services.kafka_broker import close_producer as close_kafka_producer
from app.services.pipeline_health_service import start_pipeline_health_monitor
from app.tasks.feedback_curator import start_feedback_curator
from app.tasks.drift_detector import start_drift_detector
from app.tasks.silent_failure_detector import start_silent_failure_detector

logger = logging.getLogger(__name__)


from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.redis = aioredis.from_url(
        settings.REDIS_URL, decode_responses=False
    )
    try:
        await app.state.redis.ping()
        logger.info("Redis connected")
        FastAPICache.init(RedisBackend(app.state.redis), prefix="fastapi-cache")
    except Exception:
        logger.warning("Redis not available at startup")

    consumer_task, event_dlq_task = await start_event_background_tasks(app.state.redis)
    logger.info("Event consumer + DLQ background tasks started")

    cleanup_task = await start_data_cleanup_task()
    logger.info("Data cleanup background task started")

    health_task = await start_pipeline_health_monitor(app.state.redis)
    logger.info("Pipeline health monitor background task started")

    partition_task = await start_events_partition_maintenance()
    logger.info("Events partition maintenance background task started")

    heatmap_mv_task = await start_heatmap_mv_refresh()
    logger.info("Heatmap MV refresh background task started")

    kafka_consumer_task = await start_event_background_tasks_kafka()
    if kafka_consumer_task is not None:
        logger.info("Kafka event consumer background task started")

    feedback_curator_task = await start_feedback_curator()
    if feedback_curator_task is not None:
        logger.info("Feedback curator (active-learning) background task started")

    drift_detector_task = await start_drift_detector()
    if drift_detector_task is not None:
        logger.info("Drift detector background task started")

    silent_failure_task = await start_silent_failure_detector(app.state.redis)
    if silent_failure_task is not None:
        logger.info("Silent failure detector background task started")

    yield

    consumer_task.cancel()
    event_dlq_task.cancel()
    cleanup_task.cancel()
    health_task.cancel()
    partition_task.cancel()
    heatmap_mv_task.cancel()
    if kafka_consumer_task is not None:
        kafka_consumer_task.cancel()
    if feedback_curator_task is not None:
        feedback_curator_task.cancel()
    if drift_detector_task is not None:
        drift_detector_task.cancel()
    if silent_failure_task is not None:
        silent_failure_task.cancel()
    try:
        tasks = [
            consumer_task,
            event_dlq_task,
            cleanup_task,
            health_task,
            partition_task,
            heatmap_mv_task,
        ]
        if kafka_consumer_task is not None:
            tasks.append(kafka_consumer_task)
        if feedback_curator_task is not None:
            tasks.append(feedback_curator_task)
        if drift_detector_task is not None:
            tasks.append(drift_detector_task)
        if silent_failure_task is not None:
            tasks.append(silent_failure_task)
        await asyncio.gather(*tasks, return_exceptions=True)
    except asyncio.CancelledError:
        pass
    await close_kafka_producer()
    await app.state.redis.aclose()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Middleware stack (outermost → innermost, added in reverse order)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(APIHeadersMiddleware, api_version="1.0.0", server_name="ai-vision-platform")
    app.add_middleware(StructuredLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router)

    import os
    snapshots_dir = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
    clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")
    os.makedirs(snapshots_dir, exist_ok=True)
    os.makedirs(clips_dir, exist_ok=True)
    playground_dir = os.environ.get("PLAYGROUND_DIR", "/app/playground")
    os.makedirs(playground_dir, exist_ok=True)
    floor_plans_dir = os.environ.get("FLOOR_PLAN_DIR", "/app/floor_plans")
    os.makedirs(floor_plans_dir, exist_ok=True)
    camera_streams_dir = os.environ.get("CAMERA_STREAMS_DIR", "/app/camera_streams")
    os.makedirs(camera_streams_dir, exist_ok=True)
    model_artifacts_dir = os.environ.get("MODEL_ARTIFACTS_DIR", "/app/model_artifacts")
    os.makedirs(model_artifacts_dir, exist_ok=True)
    app.mount("/snapshots", StaticFiles(directory=snapshots_dir), name="snapshots")
    app.mount("/clips", StaticFiles(directory=clips_dir), name="clips")
    app.mount("/playground", StaticFiles(directory=playground_dir), name="playground")
    app.mount("/floor-plans", StaticFiles(directory=floor_plans_dir), name="floor_plans")
    # Phase 1.5 — Training-run + evaluation artifacts (results.csv, PR/F1 curves,
    # confusion matrix PNG) live under MODEL_ARTIFACTS_DIR. Surfaced at
    # /training-runs/{job_id}/ and /model-artifacts/{eval_id}/ via the same
    # mount.
    app.mount("/training-runs", StaticFiles(directory=model_artifacts_dir), name="training_runs")
    app.mount("/model-artifacts", StaticFiles(directory=model_artifacts_dir), name="model_artifacts")

    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "ok", "service": settings.APP_NAME}

    @app.get("/health/detailed", tags=["Health"])
    async def detailed_health_check():
        from app.services.health_service import HealthService
        from app.db.session import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            svc = HealthService(db=db, redis=getattr(app.state, "redis", None))
            return await svc.comprehensive()

    Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    return app


app = create_app()
