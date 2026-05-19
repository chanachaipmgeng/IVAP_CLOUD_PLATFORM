"""Tests for Phase 1-7 (Enterprise Architecture Gaps Closure).

Phase coverage:
  * Phase 1 — Spatial heatmap Redis cache (cache hit + miss)
  * Phase 1 — InsightFace ``predict_batch`` returns list[list]
  * Phase 2 — events partition maintenance idempotency
  * Phase 2 — heatmap MV refresh service guard
  * Phase 3 — MediaMTX publisher flag + lifecycle (subprocess mocked)
  * Phase 3 — HW video capture fallback to OpenCV
  * Phase 4 — Triton client disabled by default + flag check
  * Phase 5 — Kafka broker disabled by default
  * Phase 5 — Worker Kafka publisher no-op when disabled
  * Phase 6 — ClickHouse client disabled by default
  * Phase 6 — spatial_analytics_service routing logic (range > 7d)
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import numpy as np
import pytest

# ── Phase 1 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_spatial_heatmap_cache_hit_returns_cached():
    from app.services import spatial_analytics_service as svc

    cid = uuid4()
    fake_payload = {"grid_size": 20, "cells": [{"col": 1, "row": 2, "count": 5}], "max_count": 5}

    redis = AsyncMock()
    redis.get.return_value = __import__("json").dumps(fake_payload).encode()

    out = await svc.get_spatial_heatmap_payload(
        db=MagicMock(),
        cid=cid,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
        redis=redis,
    )
    assert out == fake_payload
    redis.get.assert_awaited_once()


@pytest.mark.asyncio
async def test_spatial_heatmap_cache_miss_falls_through_to_query():
    from app.services import spatial_analytics_service as svc

    redis = AsyncMock()
    redis.get.return_value = None
    redis.set = AsyncMock()

    db = MagicMock()
    conn = MagicMock()
    conn.dialect.name = "sqlite"  # short-circuits to empty result
    db.connection = AsyncMock(return_value=conn)

    out = await svc.get_spatial_heatmap_payload(
        db=db,
        cid=None,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
        redis=redis,
    )
    assert out["cells"] == []


def test_face_recognizer_predict_batch_returns_per_frame_list():
    from worker.models.face_recognizer import FaceRecognizer

    rec = FaceRecognizer()
    fake_app = MagicMock()

    class _Face:
        def __init__(self, score: float):
            self.bbox = np.array([10.0, 20.0, 30.0, 40.0])
            self.det_score = score
            self.embedding = np.zeros(512, dtype=np.float32)

    fake_app.get.side_effect = lambda frame: [_Face(0.9)]
    rec._app = fake_app

    frames = [np.zeros((100, 100, 3), dtype=np.uint8) for _ in range(3)]
    out = rec.predict_batch(frames)
    assert len(out) == 3
    for per_frame in out:
        assert len(per_frame) == 1
        assert per_frame[0]["label"] == "face"
        assert per_frame[0]["bbox"] == [10.0, 20.0, 30.0, 40.0]


# ── Phase 2 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_events_partition_maintenance_skips_when_not_partitioned():
    from app.services import events_partition_maintenance as svc

    db = AsyncMock()
    conn = MagicMock()
    conn.dialect.name = "postgresql"
    db.connection = AsyncMock(return_value=conn)
    # check query returns None → not partitioned
    db.execute = AsyncMock()
    db.execute.return_value.scalar = MagicMock(return_value=None)

    with patch.object(svc, "AsyncSessionLocal") as ASL:
        ctx = AsyncMock()
        ctx.__aenter__.return_value = db
        ctx.__aexit__.return_value = None
        ASL.return_value = ctx
        created = await svc._ensure_monthly_partitions()
    assert created == 0


@pytest.mark.asyncio
async def test_heatmap_mv_refresh_skips_when_not_present():
    from app.services import heatmap_mv_refresh as svc

    db = AsyncMock()
    conn = MagicMock()
    conn.dialect.name = "postgresql"
    db.connection = AsyncMock(return_value=conn)
    db.execute = AsyncMock()
    db.execute.return_value.scalar = MagicMock(return_value=None)

    with patch.object(svc, "AsyncSessionLocal") as ASL:
        ctx = AsyncMock()
        ctx.__aenter__.return_value = db
        ctx.__aexit__.return_value = None
        ASL.return_value = ctx
        await svc._refresh_once()  # should not raise


# ── Phase 3 ────────────────────────────────────────────────────────────────


def test_mediamtx_publisher_disabled_by_default(monkeypatch):
    from worker import mediamtx_publisher as pub

    monkeypatch.delenv("ENABLE_MEDIAMTX_PUBLISH", raising=False)
    assert pub.is_publish_enabled() is False
    p = pub.MediaMTXPublisher("abc", 640, 480, fps=15)
    assert p.start() is False


def test_mediamtx_publisher_create_helper_returns_none_when_off(monkeypatch):
    from worker import mediamtx_publisher as pub

    monkeypatch.setenv("ENABLE_MEDIAMTX_PUBLISH", "0")
    assert pub.create_publisher_if_enabled("pid", 640, 480) is None


def test_hw_video_capture_fallback_uses_opencv(monkeypatch):
    from worker import hw_video_capture as hw

    monkeypatch.delenv("ENABLE_HW_DECODE", raising=False)
    fake = MagicMock()
    fake.isOpened.return_value = True

    with patch("cv2.VideoCapture", return_value=fake):
        cap = hw.open_capture("rtsp://example/test", "rtsp")
    assert cap.isOpened()


# ── Phase 4 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_triton_client_disabled_returns_empty(monkeypatch):
    from worker import triton_client

    monkeypatch.delenv("INFERENCE_BACKEND", raising=False)
    assert triton_client.is_triton_enabled() is False

    frames = [np.zeros((100, 100, 3), dtype=np.uint8) for _ in range(2)]
    out = await triton_client.predict_yolo(frames)
    assert out == [[], []]


# ── Phase 5 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_kafka_broker_disabled_by_default(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    assert kafka_broker.is_enabled() is False
    producer = await kafka_broker.get_producer()
    assert producer is None
    assert (await kafka_broker.publish("ai_vision.events", {"k": "v"})) is False


@pytest.mark.asyncio
async def test_worker_kafka_publisher_noop_when_disabled(monkeypatch):
    from worker import kafka_publisher

    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    # Should not raise / not call aiokafka
    await kafka_publisher.publish_event({"id": str(uuid4()), "event_type": "x"})
    await kafka_publisher.publish_pipeline_status({"status": "running"})


# ── Phase 6 ────────────────────────────────────────────────────────────────


def test_clickhouse_client_disabled_returns_none(monkeypatch):
    from app.services import clickhouse_client

    monkeypatch.delenv("ENABLE_CLICKHOUSE_ANALYTICS", raising=False)
    assert clickhouse_client.is_enabled() is False
    result = clickhouse_client.query_heatmap_long_range(
        cid=uuid4(), start_date=None, end_date=None, camera_id=None,
    )
    assert result is None


@pytest.mark.asyncio
async def test_spatial_heatmap_routes_long_range_to_clickhouse_when_enabled(monkeypatch):
    """If range > 7d AND ClickHouse returns data, service returns ClickHouse payload."""
    from app.services import spatial_analytics_service as svc

    cid = uuid4()
    start = datetime.now(timezone.utc) - timedelta(days=14)
    end = datetime.now(timezone.utc)

    redis = AsyncMock()
    redis.get.return_value = None
    redis.set = AsyncMock()

    db = MagicMock()
    conn = MagicMock()
    conn.dialect.name = "postgresql"
    db.connection = AsyncMock(return_value=conn)

    ch_payload = {
        "grid_size": 20,
        "cells": [{"col": 5, "row": 7, "count": 99}],
        "max_count": 99,
        "source": "clickhouse",
    }
    with patch(
        "app.services.clickhouse_client.query_heatmap_long_range",
        return_value=ch_payload,
    ):
        out = await svc.get_spatial_heatmap_payload(
            db=db,
            cid=cid,
            start_date=start,
            end_date=end,
            pipeline_id=None,
            camera_id=None,
            redis=redis,
        )
    assert out == ch_payload
    redis.set.assert_awaited()
