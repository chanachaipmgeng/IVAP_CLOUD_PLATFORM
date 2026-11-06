import asyncio
import inspect
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.dependencies import DBSession, RedisClient
from app.core.exceptions import register_exception_handlers
from app.core.leader_lock import run_leader_gated
from app.core.limiter import limiter
from app.middlewares import (
    APIHeadersMiddleware,
    DbSessionMiddleware,
    DeprecationHeadersMiddleware,
    IdempotencyMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
    StructuredLoggingMiddleware,
)
from app.services.event_consumer import (
    start_event_background_tasks,
    start_event_background_tasks_kafka,
)
from app.services.events_partition_maintenance import start_events_partition_maintenance
from app.services.heatmap_mv_refresh import start_heatmap_mv_refresh
from app.services.kafka_broker import close_producer as close_kafka_producer
from app.services.pipeline_health_service import start_pipeline_health_monitor
from app.services.retention_policy import start_data_retention
from app.tasks.drift_detector import start_drift_detector
from app.tasks.export_worker import start_export_worker
from app.tasks.feedback_curator import start_feedback_curator
from app.tasks.integration_worker import start_integration_worker
from app.tasks.silent_failure_detector import start_silent_failure_detector
from app.utils.log_scrub import install_pii_log_masking

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    # Redact PII/secrets from every log line before it reaches a handler (Loki
    # retains logs, so leaks outlive their usefulness — see app/utils/log_scrub.py).
    install_pii_log_masking()
    app.state.redis = aioredis.from_url(
        settings.REDIS_URL,
        decode_responses=False,
        socket_connect_timeout=5.0,
        socket_timeout=30.0,
        retry_on_timeout=True,
    )
    try:
        await app.state.redis.ping()
        logger.info("Redis connected")
        FastAPICache.init(RedisBackend(app.state.redis), prefix="fastapi-cache")
    except Exception:
        # Consumers are supervised: they wait/backoff until Redis is reachable
        # and expose ai_vision_consumer_restarts_total on recovery.
        logger.warning(
            "Redis not available at startup — event consumers will retry with backoff"
        )

    consumer_task, event_dlq_task = await start_event_background_tasks(app.state.redis)
    logger.info("Event consumer + DLQ background tasks started (supervised)")

    kafka_consumer_task = await start_event_background_tasks_kafka()
    if kafka_consumer_task is not None:
        logger.info("Kafka event consumer background task started")
        # Register the event-envelope schema with Schema Registry (no-op unless
        # SCHEMA_REGISTRY_URL is set; fail-soft).
        from app.services.schema_registry import register_event_schema

        await register_event_schema()

    export_worker_task = await start_export_worker(app.state.redis)
    if export_worker_task is not None:
        logger.info("Data export worker background task started")

    integration_worker_task = await start_integration_worker(app.state.redis)
    if integration_worker_task is not None:
        logger.info("Data integration worker background task started")

    # Singleton periodic maintenance — gated by a Redis leader lock so a
    # horizontally-scaled API runs each on exactly one replica (failover within
    # one TTL). The queue consumers above coordinate themselves (pub/sub dedup,
    # Kafka consumer group, BLPOP) and stay ungated.
    leader_task = asyncio.create_task(
        run_leader_gated(
            app.state.redis,
            "ivap:leader:maintenance",
            [
                start_events_partition_maintenance,
                start_heatmap_mv_refresh,
                start_data_retention,
                lambda: start_pipeline_health_monitor(app.state.redis),
                start_feedback_curator,
                start_drift_detector,
                lambda: start_silent_failure_detector(app.state.redis),
            ],
        )
    )
    logger.info("Leader-gated singleton maintenance supervisor started")

    yield

    consumer_task.cancel()
    event_dlq_task.cancel()
    leader_task.cancel()
    if kafka_consumer_task is not None:
        kafka_consumer_task.cancel()
    if export_worker_task is not None:
        export_worker_task.cancel()
    if integration_worker_task is not None:
        integration_worker_task.cancel()
    try:
        tasks = [consumer_task, event_dlq_task, leader_task]
        if kafka_consumer_task is not None:
            tasks.append(kafka_consumer_task)
        if export_worker_task is not None:
            tasks.append(export_worker_task)
        if integration_worker_task is not None:
            tasks.append(integration_worker_task)
        await asyncio.gather(*tasks, return_exceptions=True)
    except asyncio.CancelledError:
        pass
    await close_kafka_producer()
    # redis-py renamed the async close to aclose() in 5.0.1; 4.x (our floor) only
    # has close(). Pick whichever exists so shutdown never raises AttributeError.
    redis_client = app.state.redis
    closer = getattr(redis_client, "aclose", None) or getattr(
        redis_client, "close", None
    )
    if closer is not None:
        try:
            result = closer()
            if inspect.isawaitable(result):
                await result
        except Exception:
            logger.warning("Redis close failed during shutdown", exc_info=True)
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()

    # Disable interactive API docs + the OpenAPI schema in production so the
    # surface and schema aren't exposed publicly.
    is_production = settings.ENVIRONMENT.strip().lower() == "production"
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    # slowapi types its handler on the concrete exception; Starlette's stub
    # wants the base Exception signature.
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

    # Middleware stack (outermost → innermost, added in reverse order)
    app.add_middleware(SecurityHeadersMiddleware)
    # Innermost (added first → wraps the router): request-scoped DB session that
    # COMMITS BEFORE the response is sent (read-your-writes — see
    # middlewares/db_session.py). Sits inside Idempotency so replayed responses
    # never open a session.
    app.add_middleware(DbSessionMiddleware)
    # Replays cached responses for repeated Idempotency-Key requests, with
    # outer layers still adding headers.
    app.add_middleware(IdempotencyMiddleware)
    app.add_middleware(
        APIHeadersMiddleware, api_version="1.0.0", server_name="ai-vision-platform"
    )
    # Outer to APIHeaders so Deprecation/Sunset land on deprecated routes and
    # version-level lifecycle (see docs/api-versioning.md).
    app.add_middleware(DeprecationHeadersMiddleware)
    app.add_middleware(StructuredLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Request-ID",
            "Accept",
            "Idempotency-Key",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Retry-After",
            "Deprecation",
            "Sunset",
            "X-API-Deprecation",
            "X-API-Sunset",
            "Idempotency-Replayed",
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
    tenant_sounds_dir = media_dirs["tenant_sounds"]
    user_avatars_dir = media_dirs["user_avatars"]
    app.mount("/snapshots", StaticFiles(directory=snapshots_dir), name="snapshots")
    app.mount("/clips", StaticFiles(directory=clips_dir), name="clips")
    app.mount("/playground", StaticFiles(directory=playground_dir), name="playground")
    app.mount(
        "/floor-plans", StaticFiles(directory=floor_plans_dir), name="floor_plans"
    )
    app.mount(
        "/camera-previews",
        StaticFiles(directory=camera_previews_dir),
        name="camera_previews",
    )
    # Phase 1.5 — Training-run + evaluation artifacts (results.csv, PR/F1 curves,
    # confusion matrix PNG) live under MODEL_ARTIFACTS_DIR. Surfaced at
    # /training-runs/{job_id}/ and /model-artifacts/{eval_id}/ via the same
    # mount.
    app.mount(
        "/training-runs",
        StaticFiles(directory=model_artifacts_dir),
        name="training_runs",
    )
    app.mount(
        "/model-artifacts",
        StaticFiles(directory=model_artifacts_dir),
        name="model_artifacts",
    )
    app.mount("/exports", StaticFiles(directory=exports_dir), name="exports")
    app.mount(
        "/company-logos",
        StaticFiles(directory=company_logos_dir),
        name="company_logos",
    )
    app.mount(
        "/tenant-sounds",
        StaticFiles(directory=tenant_sounds_dir),
        name="tenant_sounds",
    )
    app.mount(
        "/user-avatars",
        StaticFiles(directory=user_avatars_dir),
        name="user_avatars",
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
    async def readiness_probe(response: Response, db: DBSession, redis: RedisClient):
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
        from app.db.session import AsyncSessionLocal
        from app.services.health_service import HealthService

        async with AsyncSessionLocal() as db:
            svc = HealthService(db=db, redis=getattr(app.state, "redis", None))
            return await svc.comprehensive()

    Instrumentator().instrument(app).expose(
        app, endpoint="/metrics", tags=["Monitoring"]
    )

    return app


app = create_app()
