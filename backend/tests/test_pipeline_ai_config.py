"""``ai_config`` validation and worker event-type / threshold helpers."""

import pytest

from app.core.exceptions import BadRequestException
from app.utils.pipeline_ai_config import validate_pipeline_ai_config
from worker.utils import (
    apply_annotation_overrides,
    derive_non_face_event_type,
    detections_triggering_event,
    filter_detections_by_labels,
    should_trigger_event,
)


def test_validate_pipeline_ai_config_empty() -> None:
    validate_pipeline_ai_config(None)
    validate_pipeline_ai_config({})
    validate_pipeline_ai_config({"target_fps": 10})


def test_validate_bbox_overlay_normalized_true() -> None:
    cfg = {"bbox_overlay": True}
    validate_pipeline_ai_config(cfg)
    assert cfg["bbox_overlay"] is True
    cfg2 = {"bbox_overlay": False}
    validate_pipeline_ai_config(cfg2)
    assert cfg2["bbox_overlay"] is True


def test_validate_bbox_overlay_rejects_non_bool() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({"bbox_overlay": "yes"})
    assert "bbox_overlay" in excinfo.value.detail


def test_validate_stream_jpeg_quality_ok() -> None:
    validate_pipeline_ai_config({"stream_jpeg_quality": 72})


def test_validate_stream_jpeg_quality_rejects_out_of_range() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({"stream_jpeg_quality": 40})
    assert "stream_jpeg_quality" in excinfo.value.detail


def test_validate_models_minimal_ok() -> None:
    validate_pipeline_ai_config(
        {
            "models": [
                {"algorithm_code": "smoke_alarm", "model_type": "yolov8"},
            ],
        }
    )


def test_validate_models_with_optional_fields() -> None:
    validate_pipeline_ai_config(
        {
            "models": [
                {
                    "algorithm_code": "fire_alarm",
                    "model_type": "yolov8",
                    "model_path": "/app/models_store/yolov8n.pt",
                    "confidence": 0.4,
                    "interval_frames": 30,
                    "condition": "run_only_if_person_detected",
                    "event_threshold": 0.35,
                },
            ],
        }
    )


def test_validate_models_duplicate_algorithm_code() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config(
            {
                "models": [
                    {"algorithm_code": "x", "model_type": "yolov8"},
                    {"algorithm_code": "x", "model_type": "yolov8"},
                ],
            }
        )
    assert "Duplicate" in excinfo.value.detail


def test_validate_models_bad_type() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config(
            {
                "models": [{"algorithm_code": "x", "model_type": "not_a_model"}],
            }
        )
    assert "unsupported" in excinfo.value.detail


def test_validate_models_too_many() -> None:
    rows = [{"algorithm_code": f"a{i}", "model_type": "yolov8"} for i in range(11)]
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({"models": rows})
    assert "more than" in excinfo.value.detail


def test_validate_roi_polygon_ok() -> None:
    validate_pipeline_ai_config(
        {
            "roi_polygon": [{"x": 0, "y": 0}, {"x": 1, "y": 0}, {"x": 0.5, "y": 1}],
            "models": [{"algorithm_code": "smoke_alarm", "model_type": "yolov8"}],
        }
    )


def test_validate_roi_rect_ok() -> None:
    validate_pipeline_ai_config(
        {
            "roi_rect": {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.5},
        }
    )


def test_validate_roi_polygon_and_rect_rejected() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config(
            {
                "roi_polygon": [{"x": 0, "y": 0}, {"x": 1, "y": 0}, {"x": 0.5, "y": 1}],
                "roi_rect": {"x": 0, "y": 0, "w": 1, "h": 1},
            }
        )
    assert "both" in excinfo.value.detail.lower()


def test_validate_models_crop_from_previous_ok() -> None:
    validate_pipeline_ai_config(
        {
            "models": [
                {"algorithm_code": "person_gate", "model_type": "yolov8"},
                {
                    "algorithm_code": "smoke_alarm",
                    "model_type": "yolov8",
                    "crop_from_previous": True,
                    "crop_padding": 0.1,
                    "crop_target_labels": ["person"],
                    "crop_fallback": "full_frame",
                },
            ],
        }
    )


def test_validate_models_crop_fallback_invalid() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config(
            {
                "models": [
                    {"algorithm_code": "a", "model_type": "yolov8"},
                    {
                        "algorithm_code": "b",
                        "model_type": "yolov8",
                        "crop_fallback": "nope",
                    },
                ],
            }
        )
    assert "crop_fallback" in excinfo.value.detail


def test_derive_non_face_event_type_from_algorithm() -> None:
    assert (
        derive_non_face_event_type(
            [{"label": "smoke", "confidence": 0.8, "algorithm_code": "smoke_alarm"}],
            "yolov8",
        )
        == "smoke_alarm"
    )


def test_derive_non_face_event_type_primary_fallback() -> None:
    assert (
        derive_non_face_event_type(
            [{"label": "person", "confidence": 0.9, "algorithm_code": "primary"}],
            "yolov8",
        )
        == "yolov8_detection"
    )


def test_should_trigger_event_per_model_event_threshold() -> None:
    assert should_trigger_event(
        [{"label": "smoke", "confidence": 0.6, "algorithm_code": "smoke_alarm"}],
        {
            "event_threshold": 0.95,
            "models": [{"algorithm_code": "smoke_alarm", "event_threshold": 0.5}],
        },
    )


def test_should_trigger_event_global_threshold_blocks() -> None:
    assert not should_trigger_event(
        [{"label": "smoke", "confidence": 0.6, "algorithm_code": "smoke_alarm"}],
        {"event_threshold": 0.7, "models": [{"algorithm_code": "smoke_alarm"}]},
    )


def test_should_trigger_event_include_labels() -> None:
    cfg = {
        "event_threshold": 0.3,
        "event_label_mode": "include",
        "event_labels": ["no_helmet", "no_vest"],
    }
    assert not should_trigger_event(
        [{"label": "person", "confidence": 0.9, "algorithm_code": "ppe"}],
        cfg,
    )
    assert should_trigger_event(
        [{"label": "no_helmet", "confidence": 0.8, "algorithm_code": "ppe"}],
        cfg,
    )
    assert should_trigger_event(
        [{"label": "NO_VEST", "confidence": 0.8, "algorithm_code": "ppe"}],
        cfg,
    )
    # Face path ignores object label list
    assert should_trigger_event(
        [
            {
                "label": "face:Unknown",
                "confidence": 0.9,
                "algorithm_code": "face",
            },
        ],
        cfg,
    )


def test_should_trigger_event_exclude_labels() -> None:
    cfg = {
        "event_threshold": 0.3,
        "event_label_mode": "exclude",
        "event_labels": ["person", "helmet"],
    }
    assert not should_trigger_event(
        [
            {"label": "person", "confidence": 0.9, "algorithm_code": "ppe"},
            {"label": "helmet", "confidence": 0.85, "algorithm_code": "ppe"},
        ],
        cfg,
    )
    assert should_trigger_event(
        [{"label": "no_helmet", "confidence": 0.8, "algorithm_code": "ppe"}],
        cfg,
    )


def test_validate_event_label_filter_include_needs_list() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config(
            {
                "event_label_mode": "include",
            },
        )
    assert "event_labels" in exc.value.detail


def test_validate_event_label_filter_ok() -> None:
    validate_pipeline_ai_config(
        {
            "event_label_mode": "include",
            "event_labels": ["a", "b"],
        },
    )
    validate_pipeline_ai_config(
        {
            "event_label_mode": "any",
            "event_labels": [],
        },
    )


def test_validate_event_label_filter_duplicate_rejected() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config(
            {
                "event_label_mode": "include",
                "event_labels": ["no_helmet", "No_Helmet"],
            },
        )
    assert "duplicate" in exc.value.detail.lower()


def test_validate_event_media_ok() -> None:
    validate_pipeline_ai_config(
        {
            "event_media": {
                "record_snapshot": True,
                "record_clip": False,
            },
        },
    )


def test_validate_event_media_bad_type() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config({"event_media": {"record_clip": 1}})
    assert "event_media" in exc.value.detail


def test_validate_clip_recording_ok() -> None:
    validate_pipeline_ai_config(
        {"clip_pre_seconds": 5, "clip_post_seconds": 5, "clip_fps": 10},
    )


def test_validate_clip_recording_bad_fps() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config({"clip_fps": 0})
    assert "clip_fps" in exc.value.detail


def test_validate_notify_ok() -> None:
    validate_pipeline_ai_config(
        {
            "notify": {
                "enabled": True,
                "for_event_types": ["face_recognition", "smoke_alarm"],
                "channel_subset": ["line", "webhook"],
            },
        },
    )


def test_validate_notify_bad_channel() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config({"notify": {"channel_subset": ["sms"]}})
    assert "channel_subset" in exc.value.detail


def test_validate_annotation_style_ok() -> None:
    validate_pipeline_ai_config(
        {
            "annotation_style": {
                "by_label": {
                    "no_helmet": {"bgr": [0, 0, 255], "label": "ฝาปิดหมวก"},
                },
                "by_algorithm_code": {
                    "ppe_1": {"bgr": [10, 20, 30]},
                },
            },
        },
    )


def test_apply_annotation_overrides_respects_face() -> None:
    dets = [
        {
            "label": "face:Unknown",
            "algorithm_code": "insightface",
            "bbox": [0, 0, 1, 1],
        },
    ]
    out = apply_annotation_overrides(
        dets,
        {
            "annotation_style": {
                "by_algorithm_code": {
                    "insightface": {"bgr": [1, 2, 3], "label": "X"},
                },
            },
        },
    )
    assert out[0].get("label", "").startswith("face")
    assert "_override_bgr" not in out[0]


def test_apply_annotation_overrides_by_label() -> None:
    dets = [
        {"label": "no_helmet", "algorithm_code": "ppe", "bbox": [0, 0, 1, 1]},
    ]
    out = apply_annotation_overrides(
        dets,
        {
            "annotation_style": {
                "by_label": {"no_helmet": {"bgr": [0, 0, 200], "label": "A"}},
            },
        },
    )
    assert out[0]["label"] == "A"
    assert out[0].get("_override_bgr") == (0, 0, 200)


def test_validate_motion_skip_ok() -> None:
    validate_pipeline_ai_config(
        {"motion_skip_inference": True, "motion_skip_threshold": 8.0},
    )


def test_validate_motion_skip_bad_bool() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config({"motion_skip_inference": "yes"})
    assert "motion_skip_inference" in exc.value.detail


def test_validate_motion_skip_threshold_out_of_range() -> None:
    with pytest.raises(BadRequestException) as exc:
        validate_pipeline_ai_config(
            {"motion_skip_inference": True, "motion_skip_threshold": 400},
        )
    assert "motion_skip_threshold" in exc.value.detail


def test_filter_detections_by_labels_person_only() -> None:
    dets = [
        {"label": "person", "confidence": 0.9},
        {"label": "bottle", "confidence": 0.8},
    ]
    out = filter_detections_by_labels(dets, ["person"])
    assert len(out) == 1
    assert out[0]["label"] == "person"


def test_event_type_from_triggering_head_not_person() -> None:
    """PPE include head — event_type must be safety_helmet, not person_detection."""
    cfg = {
        "event_threshold": 0.35,
        "event_label_mode": "include",
        "event_labels": ["head"],
    }
    dets = [
        {"label": "person", "confidence": 0.84, "algorithm_code": "person_detection"},
        {"label": "bottle", "confidence": 0.77, "algorithm_code": "person_detection"},
        {"label": "head", "confidence": 0.41, "algorithm_code": "safety_helmet"},
    ]
    triggering = detections_triggering_event(dets, cfg)
    assert len(triggering) == 1
    assert triggering[0]["label"] == "head"
    assert derive_non_face_event_type(triggering, "yolov8") == "safety_helmet"
