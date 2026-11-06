"""Distributed tracing (OpenTelemetry) — opt-in, fail-safe.

The platform already emits Prometheus metrics + structured logs + an
``X-Request-ID`` per request, but those don't show *where* latency or a dropped
event happens across ``API → Postgres → Redis → Kafka → worker``. OpenTelemetry
adds the missing span-level view.

Design constraints:
  * **Off by default.** Enabled only when ``OTEL_ENABLED`` is truthy, so local
    dev, unit tests and the default image behave exactly as before.
  * **Lazy imports.** The ``opentelemetry-*`` packages are imported *inside*
    ``setup_tracing`` — when tracing is disabled they're never imported, so the
    dependency is effectively optional and a missing package degrades to a
    warning instead of crashing the app.
  * **Correlated with existing logs.** ``current_trace_id()`` lets the
    structured-logging middleware stamp the active trace id onto every log line,
    so a log and its trace are one click apart.

Configure via env (read by the OTLP exporter / SDK):
  OTEL_ENABLED=true
  OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4318   # or jaeger/otel-collector
  OTEL_SERVICE_NAME=ivap-api                       # defaults to APP_NAME
"""

import logging
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)

_TRUTHY = {"1", "true", "yes", "on"}

# Cached after first probe so the per-request ``current_trace_id`` helper never
# repeats an import attempt.
_otel_present: bool | None = None


def tracing_enabled() -> bool:
    return os.getenv("OTEL_ENABLED", "false").strip().lower() in _TRUTHY


def _otel_available() -> bool:
    global _otel_present
    if _otel_present is None:
        try:
            import opentelemetry.trace  # noqa: F401

            _otel_present = True
        except ImportError:
            _otel_present = False
    return _otel_present


def current_trace_id() -> str | None:
    """Hex trace id of the active span, or ``None`` when tracing is inactive."""
    if not _otel_available():
        return None
    from opentelemetry import trace

    span = trace.get_current_span()
    ctx = span.get_span_context()
    if ctx and ctx.is_valid:
        return format(ctx.trace_id, "032x")
    return None


def setup_tracing(app: "FastAPI", *, engine: "AsyncEngine | None" = None) -> bool:
    """Wire OpenTelemetry into the FastAPI app. No-op unless ``OTEL_ENABLED``.

    Returns ``True`` when tracing was actually installed.
    """
    if not tracing_enabled():
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError as exc:  # gated feature on, packages missing → warn, don't crash
        logger.warning(
            "OTEL_ENABLED is set but opentelemetry packages are not installed "
            "(%s). Install requirements.otel.txt to enable tracing.",
            exc,
        )
        return False

    from app.core.config import get_settings

    settings = get_settings()
    service_name = os.getenv("OTEL_SERVICE_NAME") or settings.APP_NAME

    provider = TracerProvider(resource=Resource.create({SERVICE_NAME: service_name}))
    # Endpoint/headers are read from standard OTEL_EXPORTER_OTLP_* env vars.
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)

    # ``/health`` and ``/metrics`` are high-frequency probes — excluding them
    # keeps the trace backend signal-rich and the bill down.
    FastAPIInstrumentor.instrument_app(
        app, excluded_urls="health,health/detailed,metrics"
    )

    # Best-effort instrumentation of the data layers; each is optional.
    try:
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

        if engine is not None:
            SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
        else:
            SQLAlchemyInstrumentor().instrument()
    except Exception as exc:  # pragma: no cover - instrumentation is best-effort
        logger.warning("SQLAlchemy tracing not enabled: %s", exc)

    try:
        from opentelemetry.instrumentation.redis import RedisInstrumentor

        RedisInstrumentor().instrument()
    except Exception as exc:  # pragma: no cover
        logger.warning("Redis tracing not enabled: %s", exc)

    logger.info("OpenTelemetry tracing enabled (service=%s)", service_name)
    return True
