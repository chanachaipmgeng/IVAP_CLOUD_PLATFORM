"""``ai_config`` validation and worker event-type / threshold helpers."""

import pytest

from app.core.exceptions import BadRequestException
from app.utils.pipeline_ai_config import validate_pipeline_ai_config
from worker.utils import derive_non_face_event_type, should_trigger_event


def test_validate_pipeline_ai_config_empty() -> None:
    validate_pipeline_ai_config(None)
    validate_pipeline_ai_config({})
    validate_pipeline_ai_config({"target_fps": 10})


def test_validate_models_minimal_ok() -> None:
    validate_pipeline_ai_config({
        "models": [
            {"algorithm_code": "smoke_alarm", "model_type": "yolov8"},
        ],
    })


def test_validate_models_with_optional_fields() -> None:
    validate_pipeline_ai_config({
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
    })


def test_validate_models_duplicate_algorithm_code() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({
            "models": [
                {"algorithm_code": "x", "model_type": "yolov8"},
                {"algorithm_code": "x", "model_type": "yolov8"},
            ],
        })
    assert "Duplicate" in excinfo.value.detail


def test_validate_models_bad_type() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({
            "models": [{"algorithm_code": "x", "model_type": "not_a_model"}],
        })
    assert "unsupported" in excinfo.value.detail


def test_validate_models_too_many() -> None:
    rows = [{"algorithm_code": f"a{i}", "model_type": "yolov8"} for i in range(11)]
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({"models": rows})
    assert "more than" in excinfo.value.detail


def test_validate_roi_polygon_ok() -> None:
    validate_pipeline_ai_config({
        "roi_polygon": [{"x": 0, "y": 0}, {"x": 1, "y": 0}, {"x": 0.5, "y": 1}],
        "models": [{"algorithm_code": "smoke_alarm", "model_type": "yolov8"}],
    })


def test_validate_roi_rect_ok() -> None:
    validate_pipeline_ai_config({
        "roi_rect": {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.5},
    })


def test_validate_roi_polygon_and_rect_rejected() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({
            "roi_polygon": [{"x": 0, "y": 0}, {"x": 1, "y": 0}, {"x": 0.5, "y": 1}],
            "roi_rect": {"x": 0, "y": 0, "w": 1, "h": 1},
        })
    assert "both" in excinfo.value.detail.lower()


def test_validate_models_crop_from_previous_ok() -> None:
    validate_pipeline_ai_config({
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
    })


def test_validate_models_crop_fallback_invalid() -> None:
    with pytest.raises(BadRequestException) as excinfo:
        validate_pipeline_ai_config({
            "models": [
                {"algorithm_code": "a", "model_type": "yolov8"},
                {"algorithm_code": "b", "model_type": "yolov8", "crop_fallback": "nope"},
            ],
        })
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
