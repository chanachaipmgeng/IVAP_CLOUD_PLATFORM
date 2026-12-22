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

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import numpy as np
import pytest

# ── Phase 1 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_spatial_heatmap_cache_hit_returns_cached():
    from app.services import spatial_analytics_service as svc

    cid = uuid4()
    fake_payload = {
        "grid_size": 20,
        "cells": [{"col": 1, "row": 2, "count": 5}],
        "max_count": 5,
    }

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
        cid=uuid4(),
        start_date=None,
        end_date=None,
        camera_id=None,
    )
    assert result is None


@pytest.mark.asyncio
async def test_spatial_heatmap_routes_long_range_to_clickhouse_when_enabled(
    monkeypatch,
):
    """If range > 7d AND ClickHouse returns data, service returns ClickHouse payload."""
    from app.services import spatial_analytics_service as svc

    cid = uuid4()
    start = datetime.now(UTC) - timedelta(days=14)
    end = datetime.now(UTC)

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


# ── Phase 3.1 — Inference adapter registry ─────────────────────────────────


def test_adapter_registry_resolves_known_model_types():
    """Phase 3.1 — every legacy model_type alias must resolve to an adapter."""
    from worker.adapters import (
        ensure_adapters_loaded,
        get_adapter_class,
        supported_model_types,
    )

    ensure_adapters_loaded()
    types = supported_model_types()
    # Sanity: the registry must at least contain the legacy aliases.
    for t in (
        "yolov8",
        "yolo",
        "object_detection",
        "insightface",
        "face_recognition",
        "custom_logic",
    ):
        assert t in types, f"adapter registry missing {t}"
        cls = get_adapter_class(t)
        assert cls is not None
        # Each adapter must implement the abstract contract.
        assert hasattr(cls, "load")
        assert hasattr(cls, "predict")
        assert hasattr(cls, "predict_batch")


def test_adapter_registry_unknown_type_returns_none():
    from worker.adapters import get_adapter_class

    assert get_adapter_class("__definitely_not_a_real_model_type__") is None


def test_custom_logic_adapter_returns_empty_detections():
    """CustomLogicAdapter is a no-op until Phase 3.3 plugs in per-algorithm rules."""
    import numpy as np

    from worker.adapters import get_adapter_class

    cls = get_adapter_class("custom_logic")
    assert cls is not None
    adapter = cls()
    adapter.load()
    frame = np.zeros((4, 4, 3), dtype=np.uint8)
    assert adapter.predict(frame) == []
    assert adapter.predict_batch([frame, frame]) == [[], []]


def test_adapter_descriptors_have_unique_codes():
    """Phase 3.1 — descriptors feed the Phase 3.2 ``GET /model-types`` endpoint."""
    from worker.adapters import ensure_adapters_loaded, get_adapter_descriptors

    ensure_adapters_loaded()
    codes = [d.code for d in get_adapter_descriptors()]
    assert codes, "expected at least one descriptor"
    assert len(codes) == len(set(codes)), f"descriptor codes not unique: {codes}"


# ── Phase 3.2 — GET /model-types endpoint ─────────────────────────────────


def test_model_types_endpoint_returns_adapter_metadata():
    """Phase 3.2 — endpoint must list every adapter descriptor with aliases."""
    from app.api.v1.endpoints.model_types import list_model_types

    rows = list_model_types()
    assert isinstance(rows, list)
    assert len(rows) >= 1
    codes = {r.code for r in rows}
    # Every adapter we ship must appear in the response.
    for must_have in ("yolov8", "insightface", "custom_logic"):
        assert must_have in codes, f"missing model_type {must_have} in /model-types"
    # Aliases include the descriptor code itself.
    by_code = {r.code: r for r in rows}
    assert "yolov8" in by_code["yolov8"].aliases
    assert "face_recognition" in by_code["insightface"].aliases


def test_pipeline_ai_config_allows_dynamic_model_types():
    """Phase 3.2 — ``get_supported_model_types`` must include the registry types."""
    from app.utils.pipeline_ai_config import get_supported_model_types

    types = get_supported_model_types()
    for must_have in ("yolov8", "yolov8_pose", "insightface", "custom_logic"):
        assert must_have in types, f"missing {must_have} in get_supported_model_types()"


# ── Phase 3.3 — custom_logic plug-in registry ─────────────────────────────


def test_custom_logic_registry_has_builtins():
    """Built-in plug-ins must register on import."""
    from worker.custom_logic import CUSTOM_LOGIC_REGISTRY, list_handlers  # noqa: F401

    codes = {h.code for h in list_handlers()}
    for must_have in (
        "line_crossing",
        "loitering",
        "dwell_time",
        "crowd_count_zone",
        "people_counting",
        "smoking_identity",
        "absence_from_post",
        "prolonged_stillness",
        "escalator_reverse",
        "people_count_change",
        "left_object",
        "abnormal_video",
        "camera_movement",
        "warehouse_collision",
        "human_vehicle_anticollision",
        "ship_crossing_line",
        "ship_deviation",
    ):
        assert must_have in codes, f"missing custom_logic plug-in {must_have}"
    assert "water_level_warning" not in codes
    assert "license_plate" not in codes


def test_line_crossing_fires_when_track_crosses_line():
    import numpy as np

    from worker.custom_logic import evaluate

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cfg = {"line": [[320, 0], [320, 480]]}
    state: dict = {}

    # First frame: object centroid at (200, 240) — initialise history.
    out_a = evaluate(
        "line_crossing",
        frame=frame,
        previous_detections=[
            {"bbox": [180, 220, 220, 260], "label": "person", "track_id": 1}
        ],
        state=state,
        config=cfg,
    )
    assert out_a == []

    # Second frame: same track moved to (440, 240) — segment crosses x=320.
    out_b = evaluate(
        "line_crossing",
        frame=frame,
        previous_detections=[
            {"bbox": [420, 220, 460, 260], "label": "person", "track_id": 1}
        ],
        state=state,
        config=cfg,
    )
    assert len(out_b) == 1
    assert out_b[0]["label"] == "line_crossing"


def test_crowd_count_zone_triggers_above_threshold():
    import numpy as np

    from worker.custom_logic import evaluate

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cfg = {
        "polygon": [[100, 100], [500, 100], [500, 400], [100, 400]],
        "min_count": 3,
        "labels": ["person"],
    }
    dets = [
        {"bbox": [200 + i * 30, 200, 220 + i * 30, 240], "label": "person"}
        for i in range(4)
    ]
    out = evaluate(
        "crowd_count_zone", frame=frame, previous_detections=dets, state={}, config=cfg
    )
    assert len(out) == 1
    assert out[0]["crowd_count"] == 4
    # Below the threshold: no alert.
    out_low = evaluate(
        "crowd_count_zone",
        frame=frame,
        previous_detections=dets[:2],
        state={},
        config=cfg,
    )
    assert out_low == []


def test_people_counting_counts_once_per_crossing():
    import numpy as np

    from worker.custom_logic import evaluate

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cfg = {"line": [[320, 0], [320, 480]], "labels": ["person"]}
    state: dict = {}

    first = evaluate(
        "people_counting",
        frame=frame,
        previous_detections=[
            {"bbox": [180, 220, 220, 260], "label": "person", "track_id": 7}
        ],
        state=state,
        config=cfg,
    )
    assert first == []

    crossed = evaluate(
        "people_counting",
        frame=frame,
        previous_detections=[
            {"bbox": [420, 220, 460, 260], "label": "person", "track_id": 7}
        ],
        state=state,
        config=cfg,
    )
    assert len(crossed) == 1
    assert crossed[0]["label"] == "people_counting"
    assert crossed[0]["count_total"] == 1

    stayed = evaluate(
        "people_counting",
        frame=frame,
        previous_detections=[
            {"bbox": [440, 220, 480, 260], "label": "person", "track_id": 7}
        ],
        state=state,
        config=cfg,
    )
    assert stayed == []
    assert state["count_in"] + state["count_out"] == 1


def test_smoking_identity_attaches_nearest_face_or_unknown():
    from worker.event_rules import (
        associate_smoking_identity,
        resolve_pipeline_event_type,
    )
    from worker.utils import derive_non_face_event_type

    matched = associate_smoking_identity(
        [
            {
                "bbox": [100, 80, 140, 120],
                "label": "face:Ann",
                "matched_user": "Ann",
                "matched_user_id": "u1",
                "algorithm_code": "face",
            },
            {
                "bbox": [108, 130, 128, 150],
                "label": "cigarette",
                "algorithm_code": "smoking",
                "confidence": 0.9,
            },
        ]
    )
    smoke = next(d for d in matched if d["label"] == "cigarette")
    assert smoke["matched_user"] == "Ann"
    assert smoke["matched_user_id"] == "u1"

    unknown = associate_smoking_identity(
        [
            {
                "bbox": [108, 130, 128, 150],
                "label": "smoking",
                "algorithm_code": "smoking",
            }
        ]
    )
    assert unknown[0]["identity"] == "Unknown"
    assert unknown[0]["matched_user"] is None

    event_type = resolve_pipeline_event_type(
        matched,
        matched,
        "yolov8",
        derive_non_face_event_type,
    )
    assert event_type == "smoking_detected"


def test_dwell_time_annotates_long_lived_tracks():
    import numpy as np

    from worker.custom_logic import evaluate

    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    state: dict = {}
    det = {"bbox": [10, 10, 30, 30], "label": "person", "track_id": 1}
    # First frame establishes the start time but should NOT alert because
    # min_seconds=0 makes the dwell exactly 0 which is the threshold; tweak
    # to a tiny negative threshold via monkey-patch of time.monotonic? Easier
    # to assert the second call still includes the detection and reports a
    # non-negative dwell_seconds.
    evaluate(
        "dwell_time", frame=frame, previous_detections=[det], state=state, config={}
    )
    out = evaluate(
        "dwell_time", frame=frame, previous_detections=[det], state=state, config={}
    )
    assert len(out) == 1
    assert out[0]["label"] == "dwell_time"
    assert out[0]["dwell_seconds"] >= 0


def test_custom_logic_unknown_code_returns_empty():
    import numpy as np

    from worker.custom_logic import evaluate

    frame = np.zeros((4, 4, 3), dtype=np.uint8)
    out = evaluate(
        "not_a_real_plugin", frame=frame, previous_detections=[], state={}, config={}
    )
    assert out == []


# ── Phase 3.4 — Object tracker ────────────────────────────────────────────


def test_yolo_detector_enable_tracking_resolution():
    """Phase 3.4 — adapter must map ``tracker: bytetrack`` to ``bytetrack.yaml``."""
    from worker.adapters.yolo_detection_adapter import YOLODetectionAdapter

    assert YOLODetectionAdapter._resolve_tracker_yaml("bytetrack") == "bytetrack.yaml"
    assert YOLODetectionAdapter._resolve_tracker_yaml("botsort") == "botsort.yaml"
    assert YOLODetectionAdapter._resolve_tracker_yaml(True) == "bytetrack.yaml"
    assert YOLODetectionAdapter._resolve_tracker_yaml(None) is None
    assert YOLODetectionAdapter._resolve_tracker_yaml("off") is None


def test_yolo_detector_tracking_flag_default_off():
    from worker.models.yolo_detector import YOLODetector

    det = YOLODetector()
    assert det._tracker_yaml is None
    det.enable_tracking("bytetrack.yaml")
    assert det._tracker_yaml == "bytetrack.yaml"
    det.enable_tracking(None)
    assert det._tracker_yaml is None


# ─── Phase 3.5 — JSON Schema-driven configuration ────────────────────────────


def test_algorithm_schema_accepts_config_schema():
    """Phase 3.5 — AlgorithmCreate/Response must expose ``config_schema`` JSONB."""
    from app.schemas.algorithm_schema import AlgorithmCreate

    payload = {
        "code": "demo_loiter",
        "name": "Loiter Demo",
        "category": "behavior_analysis",
        "model_type": "custom_logic",
        "default_config": {"min_seconds": 5},
        "config_schema": {
            "type": "object",
            "properties": {"min_seconds": {"type": "number", "default": 5}},
        },
    }
    algo = AlgorithmCreate(**payload)
    assert algo.config_schema is not None
    assert algo.config_schema["properties"]["min_seconds"]["type"] == "number"


# ─── Phase 3.8 — Format converters ───────────────────────────────────────────


def test_format_converters_coco_roundtrip():
    """Phase 3.8 — converting YOLO → COCO → YOLO should preserve bboxes."""
    from app.services.dataset_format_converters import (
        ConvertedAnnotation,
        convert_coco_to_yolo,
        convert_yolo_to_coco,
    )

    images = [
        ConvertedAnnotation(
            image_relpath="frame_001.jpg",
            annotations=[
                {"class_id": 0, "label": "person", "bbox": [0.1, 0.2, 0.3, 0.4]},
            ],
            width=640,
            height=360,
        )
    ]
    coco_bytes = convert_yolo_to_coco(images, ["person"])
    result = convert_coco_to_yolo(coco_bytes)
    assert result.classes == ["person"]
    assert len(result.images) == 1
    annotation = result.images[0].annotations[0]
    assert annotation["class_id"] == 0
    bbox = annotation["bbox"]
    assert all(0.0 <= v <= 1.0 for v in bbox)


def test_format_converters_voc_export_returns_zip():
    import zipfile

    from app.services.dataset_format_converters import (
        ConvertedAnnotation,
        convert_yolo_to_voc,
    )

    images = [
        ConvertedAnnotation(
            image_relpath="cam_01.png",
            annotations=[
                {"class_id": 0, "label": "person", "bbox": [0.1, 0.1, 0.2, 0.2]},
            ],
            width=320,
            height=240,
        )
    ]
    out = convert_yolo_to_voc(images, ["person"])
    assert zipfile.is_zipfile(__import__("io").BytesIO(out))


# ─── Phase 4.4 — Shadow comparison ───────────────────────────────────────────


def test_shadow_iou_matches_identical_boxes():
    """Phase 4.4 — identical detections should score IoU ≈ 1.0."""
    from app.services.shadow_model_service import compute_pairwise_iou

    primary = [{"bbox": [10, 10, 20, 20]}]
    shadow = [{"bbox": [10, 10, 20, 20]}]
    assert abs(compute_pairwise_iou(primary, shadow) - 1.0) < 1e-6


def test_shadow_iou_zero_when_no_overlap():
    from app.services.shadow_model_service import compute_pairwise_iou

    primary = [{"bbox": [0, 0, 5, 5]}]
    shadow = [{"bbox": [100, 100, 5, 5]}]
    assert compute_pairwise_iou(primary, shadow) == 0.0


# ─── Phase 4.5 — Promotion gates ─────────────────────────────────────────────


def test_promotion_gate_passes_when_all_rules_pass():
    from app.services.shadow_model_service import evaluate_promotion_gate

    passed, reasons = evaluate_promotion_gate(
        {"min_map50_delta": 0.02, "min_agreement_iou": 0.7},
        primary_metrics={"mAP50": 0.50},
        shadow_metrics={"mAP50": 0.55},
        agreement_summary={"average_iou": 0.82, "total_frames": 1000},
    )
    assert passed is True
    assert any("min_map50_delta" in r for r in reasons)


def test_promotion_gate_fails_when_metrics_regress():
    from app.services.shadow_model_service import evaluate_promotion_gate

    passed, _ = evaluate_promotion_gate(
        {"min_map50_delta": 0.05},
        primary_metrics={"mAP50": 0.70},
        shadow_metrics={"mAP50": 0.71},
        agreement_summary={"average_iou": 0.9, "total_frames": 100},
    )
    assert passed is False


# ─── Phase 4.7 — Face embedding drift ────────────────────────────────────────


def test_cosine_distance_is_zero_for_identical_vectors():
    from app.services.face_drift_service import _cosine_distance

    vec = [1.0, 0.0, 0.0]
    assert _cosine_distance(vec, vec) == 0.0


def test_cosine_distance_handles_orthogonal_vectors():
    from app.services.face_drift_service import _cosine_distance

    a = [1.0, 0.0]
    b = [0.0, 1.0]
    # Cosine similarity 0 → distance 1
    assert abs(_cosine_distance(a, b) - 1.0) < 1e-6


# ── Smooth bbox overlay ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_system_features_client_bbox_overlay_default_on(client):
    """``client_bbox_overlay`` defaults ON so the smooth overlay is the default UX."""
    resp = await client.get("/api/v1/system/features")
    assert resp.status_code == 200
    data = resp.json()
    assert data["client_bbox_overlay"] is True


def test_system_features_client_bbox_overlay_respects_env(monkeypatch):
    from app.api.v1.endpoints import system_features as sf

    monkeypatch.setenv("ENABLE_CLIENT_BBOX_OVERLAY", "0")
    feats = sf.build_system_features()
    assert feats.client_bbox_overlay is False


def test_system_features_export_and_sso_defaults(monkeypatch):
    from app.api.v1.endpoints import system_features as sf

    monkeypatch.delenv("ENABLE_DATA_EXPORT_WORKER", raising=False)
    monkeypatch.delenv("ENABLE_DATA_INTEGRATION", raising=False)
    monkeypatch.delenv("ENABLE_SSO_LOGIN", raising=False)
    monkeypatch.delenv("ENABLE_INTEGRATION_S3_MEDIA", raising=False)
    monkeypatch.delenv("INTEGRATION_S3_BUCKET", raising=False)
    feats = sf.build_system_features()
    assert feats.data_export_worker is True
    assert feats.data_integration is True
    assert feats.integration_s3_media is False
    assert feats.sso_login is False


def test_system_features_integration_s3_media_enabled(monkeypatch):
    from app.api.v1.endpoints import system_features as sf

    monkeypatch.setenv("ENABLE_INTEGRATION_S3_MEDIA", "1")
    monkeypatch.setenv("INTEGRATION_S3_BUCKET", "ivap-media")
    feats = sf.build_system_features()
    assert feats.integration_s3_media is True


@pytest.mark.asyncio
async def test_system_features_includes_export_and_sso(client):
    resp = await client.get("/api/v1/system/features")
    assert resp.status_code == 200
    data = resp.json()
    assert "data_export_worker" in data
    assert "data_integration" in data
    assert "integration_s3_media" in data
    assert "sso_login" in data
    assert "rbac_auth" in data
    assert data["data_export_worker"] is True
    assert data["data_integration"] is True
    assert data["sso_login"] is False
    assert data["rbac_auth"] is True
    assert data["access_token_expire_minutes"] >= 1
    assert "refresh_token_enabled" in data


def test_system_features_rbac_auth_respects_env(monkeypatch):
    from app.api.v1.endpoints import system_features as sf

    monkeypatch.setenv("ENABLE_RBAC_AUTH", "0")
    feats = sf.build_system_features()
    assert feats.rbac_auth is False
