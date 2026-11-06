"""
Prometheus metric definitions and tracking helpers.

Metrics are registered once at import time; helper functions provide a clean
API so callers don't need to interact with label sets directly.
"""

import time
from functools import wraps

from prometheus_client import Counter, Gauge, Histogram

# ── HTTP ──────────────────────────────────────────────────────────────────
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)
http_request_duration = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0],
)

# ── Database ──────────────────────────────────────────────────────────────
db_query_duration = Histogram(
    "db_query_duration_seconds",
    "Database query latency",
    ["operation", "table"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0],
)

# ── AI / Inference ────────────────────────────────────────────────────────
ai_inference_duration = Histogram(
    "ai_inference_duration_seconds",
    "AI model inference latency",
    ["model_name"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0],
)
detection_count = Counter(
    "detection_count",
    "Total detections",
    ["detection_type", "model"],
)
alert_count = Counter(
    "alert_count",
    "Alerts generated",
    ["alert_type", "severity"],
)

# ── WebSocket ─────────────────────────────────────────────────────────────
ws_connections_active = Gauge(
    "websocket_connections_active",
    "Active WebSocket connections",
)
ws_messages_total = Counter(
    "websocket_messages_total",
    "WebSocket messages",
    ["message_type"],
)

# ── Pipelines / Streams ──────────────────────────────────────────────────
active_pipelines = Gauge(
    "active_pipelines",
    "Running inference pipelines",
)

# ── Generic ───────────────────────────────────────────────────────────────
custom_histogram = Histogram(
    "custom_histogram",
    "Custom histogram",
    ["metric_name"],
    buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0],
)


# ── Helper functions ──────────────────────────────────────────────────────


def track_http_request(
    method: str, endpoint: str, status_code: int, duration: float
) -> None:
    http_requests_total.labels(
        method=method, endpoint=endpoint, status_code=status_code
    ).inc()
    http_request_duration.labels(method=method, endpoint=endpoint).observe(duration)


def track_db_query(operation: str, table: str, duration: float) -> None:
    db_query_duration.labels(operation=operation, table=table).observe(duration)


def track_inference(model_name: str, duration: float) -> None:
    ai_inference_duration.labels(model_name=model_name).observe(duration)


def track_detection(detection_type: str, model: str) -> None:
    detection_count.labels(detection_type=detection_type, model=model).inc()


def track_alert(alert_type: str, severity: str) -> None:
    alert_count.labels(alert_type=alert_type, severity=severity).inc()


def measure_time(metric_name: str):
    """Decorator that records function duration to *custom_histogram*."""

    def decorator(func):
        @wraps(func)
        async def _async(*args, **kwargs):
            t0 = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                custom_histogram.labels(metric_name=metric_name).observe(
                    time.time() - t0
                )

        @wraps(func)
        def _sync(*args, **kwargs):
            t0 = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                custom_histogram.labels(metric_name=metric_name).observe(
                    time.time() - t0
                )

        import asyncio

        return _async if asyncio.iscoroutinefunction(func) else _sync

    return decorator
