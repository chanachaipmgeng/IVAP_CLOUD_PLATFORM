"""Import and exercise ``app.utils.metrics`` after clearing registry collisions."""

from __future__ import annotations

import asyncio
import sys

import pytest
from prometheus_client import REGISTRY


def _clear_http_and_custom_metrics() -> None:
    """Drop collectors that share names with ``app.utils.metrics`` definitions."""
    victims = []
    for coll, names in list(REGISTRY._collector_to_names.items()):
        joined = " ".join(names)
        if any(
            key in joined
            for key in (
                "http_requests",
                "http_request_duration",
                "db_query_duration",
                "ai_inference_duration",
                "detection_count",
                "alert_count",
                "websocket_connections",
                "websocket_messages",
                "active_pipelines",
                "custom_histogram",
            )
        ):
            victims.append(coll)
    for coll in victims:
        try:
            REGISTRY.unregister(coll)
        except Exception:
            pass


@pytest.fixture()
def metrics_mod():
    _clear_http_and_custom_metrics()
    sys.modules.pop("app.utils.metrics", None)
    import app.utils.metrics as metrics

    yield metrics
    # leave module cached for subsequent imports in this process


def test_metrics_track_helpers(metrics_mod):
    m = metrics_mod
    m.track_http_request("GET", "/health", 200, 0.01)
    m.track_db_query("select", "events", 0.002)
    m.track_inference("yolo", 0.05)
    m.track_detection("person", "yolov8")
    m.track_alert("ppe", "high")

    @m.measure_time("sync_probe")
    def _sync():
        return 7

    assert _sync() == 7


@pytest.mark.asyncio
async def test_metrics_measure_time_async(metrics_mod):
    m = metrics_mod

    @m.measure_time("async_probe")
    async def _async():
        await asyncio.sleep(0)
        return 9

    assert await _async() == 9
