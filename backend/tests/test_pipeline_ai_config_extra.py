"""Extra ai_config validation branches (notify / ROI / schedule / motion)."""

from __future__ import annotations

import pytest

from app.core.exceptions import BadRequestException
from app.utils.pipeline_ai_config import validate_pipeline_ai_config


def test_notify_and_event_media_ok_and_bad():
    validate_pipeline_ai_config(
        {
            "event_media": {"record_snapshot": True, "record_clip": False},
            "notify": {
                "enabled": True,
                "for_event_types": ["ppe_missing", "fire"],
                "channel_subset": ["email", "webhook"],
            },
        }
    )
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"event_media": "nope"})
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"notify": {"enabled": "yes"}})
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"notify": {"for_event_types": ["a", "A"]}})
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"notify": {"channel_subset": ["carrier_pigeon"]}})


def test_annotation_style_and_roi():
    validate_pipeline_ai_config(
        {
            "annotation_style": {
                "by_label": {"person": {"label": "Person", "bgr": [0, 255, 0]}},
            }
        }
    )
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"annotation_style": {"by_label": {"x": "bad"}}})

    validate_pipeline_ai_config({"roi_rect": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5}})
    validate_pipeline_ai_config(
        {
            "roi_polygon": [
                {"x": 0.0, "y": 0.0},
                {"x": 1.0, "y": 0.0},
                {"x": 1.0, "y": 1.0},
                {"x": 0.0, "y": 1.0},
            ]
        }
    )
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config(
            {
                "roi_polygon": [
                    {"x": 0, "y": 0},
                    {"x": 1, "y": 0},
                    {"x": 1, "y": 1},
                ],
                "roi_rect": {"x": 0, "y": 0, "w": 1, "h": 1},
            }
        )


def test_schedule_clip_motion_label_filter():
    validate_pipeline_ai_config(
        {
            "schedule": {
                "enabled": True,
                "days": ["Mon", "Tue"],
                "time_start": "08:00",
                "time_end": "17:00",
            },
            "clip_pre_seconds": 2,
            "clip_post_seconds": 3,
            "clip_fps": 10,
            "motion_skip_inference": True,
            "motion_skip_threshold": 4.0,
            "event_label_mode": "include",
            "event_labels": ["person", "helmet"],
        }
    )
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"schedule": "bad"})
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config(
            {"motion_skip_inference": True, "motion_skip_threshold": 300}
        )
    with pytest.raises(BadRequestException):
        validate_pipeline_ai_config({"event_label_mode": "include"})
