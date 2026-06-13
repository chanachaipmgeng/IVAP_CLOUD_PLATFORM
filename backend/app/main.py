import asyncio
import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import redis.asyncio as aioredis
from fastapi import FastAPI, Response

from app.core.dependencies import DBSession, RedisClient
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend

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
from app.tasks.export_worker import start_export_worker
from app.tasks.integration_worker import start_integration_worker
from app.tasks.silent_failure_detector import start_silent_failure_detector

logger = logging.getLogger(__name__)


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

    export_worker_task = await start_export_worker(app.state.redis)
    if export_worker_task is not None:
        logger.info("Data export worker background task started")

    integration_worker_task = await start_integration_worker(app.state.redis)
    if integration_worker_task is not None:
        logger.info("Data integration worker background task started")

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
    if export_worker_task is not None:
        export_worker_task.cancel()
    if integration_worker_task is not None:
        integration_worker_task.cancel()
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
        if export_worker_task is not None:
            tasks.append(export_worker_task)
        if integration_worker_task is not None:
            tasks.append(integration_worker_task)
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
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-ID", "Accept"],
        expose_headers=[
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Retry-After",
        ],
    )

    register_exception_handlers(app)

    # Distributed tracing — no-op unless OTEL_ENABLED (see app/core/tracing.py).
    from app.core.tracing import setup_tracing
    from app.db.session import engine as db_engine

    setup_tracing(app, engine=db_engine)

    app.include_router(api_router)

    from app.utils.runtime_paths import media_directories

    media_dirs = media_directories()
    snapshots_dir = media_dirs["snapshots"]
    clips_dir = media_dirs["clips"]
    playground_dir = media_dirs["playground"]
    floor_plans_dir = media_dirs["floor_plans"]
    camera_previews_dir = media_dirs["camera_previews"]
    model_artifacts_dir = media_dirs["model_artifacts"]
    exports_dir = media_dirs["exports"]
    company_logos_dir = media_dirs["company_logos"]
    app.mount("/snapshots", StaticFiles(directory=snapshots_dir), name="snapshots")
    app.mount("/clips", StaticFiles(directory=clips_dir), name="clips")
    app.mount("/playground", StaticFiles(directory=playground_dir), name="playground")
    app.mount("/floor-plans", StaticFiles(directory=floor_plans_dir), name="floor_plans")
    app.mount("/camera-previews", StaticFiles(directory=camera_previews_dir), name="camera_previews")
    # Phase 1.5 — Training-run + evaluation artifacts (results.csv, PR/F1 curves,
    # confusion matrix PNG) live under MODEL_ARTIFACTS_DIR. Surfaced at
    # /training-runs/{job_id}/ and /model-artifacts/{eval_id}/ via the same
    # mount.
    app.mount("/training-runs", StaticFiles(directory=model_artifacts_dir), name="training_runs")
    app.mount("/model-artifacts", StaticFiles(directory=model_artifacts_dir), name="model_artifacts")
    app.mount("/exports", StaticFiles(directory=exports_dir), name="exports")
    app.mount(
        "/company-logos",
        StaticFiles(directory=company_logos_dir),
        name="company_logos",
    )

    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "ok", "service": settings.APP_NAME}

    @app.get("/livez", tags=["Health"], include_in_schema=False)
    async def liveness_probe():
        # Liveness: the process is up and the event loop is responsive. No I/O,
        # so a transient DB/Redis blip never triggers a pod restart.
        return {"status": "alive"}

    @app.get("/readyz", tags=["Health"], include_in_schema=False)
    async def readiness_probe(
        response: Response, db: DBSession, redis: RedisClient
    ):
        # Readiness: serve traffic only once the core dependencies (DB + Redis)
        # are reachable. Returns 503 until ready so the LB / K8s holds traffic.
        from sqlalchemy import text

        checks: dict[str, str] = {}
        ready = True
        try:
            await db.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "error"
            ready = False
        try:
            await redis.ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "error"
            ready = False
        if not ready:
            response.status_code = 503
        return {"status": "ready" if ready else "not_ready", "checks": checks}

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
