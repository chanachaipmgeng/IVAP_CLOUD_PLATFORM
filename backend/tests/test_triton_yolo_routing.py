"""Tests การตัดสินใจ route YOLO ไป Triton (worker/triton_client.yolo_eligible).

Registered weights come from ``TRITON_YOLO_WEIGHT`` (single basename or
comma-separated allowlist). Custom / unlisted weights and tracking stay local.
"""

from __future__ import annotations

from worker.triton_client import triton_yolo_weights, yolo_eligible


def test_default_weight_is_eligible():
    assert yolo_eligible(None, False) is True
    assert yolo_eligible("yolov8n.pt", False) is True
    assert yolo_eligible("/app/.cache/yolo/yolov8n.pt", False) is True


def test_custom_weight_not_eligible():
    assert yolo_eligible("/app/models/platform/ppe_helmet.pt", False) is False
    assert yolo_eligible("best.pt", False) is False


def test_tracking_not_eligible():
    assert yolo_eligible(None, True) is False
    assert yolo_eligible("yolov8n.pt", True) is False


def test_env_override_changes_expected_weight(monkeypatch):
    monkeypatch.setenv("TRITON_YOLO_WEIGHT", "yolov8s.pt")
    assert yolo_eligible("/weights/yolov8s.pt", False) is True
    assert yolo_eligible("yolov8n.pt", False) is False


def test_comma_separated_allowlist(monkeypatch):
    monkeypatch.setenv(
        "TRITON_YOLO_WEIGHT", "yolov8n.pt, ivap_th_ppe_core_v1.pt, "
    )
    assert triton_yolo_weights() == {"yolov8n.pt", "ivap_th_ppe_core_v1.pt"}
    assert yolo_eligible("yolov8n.pt", False) is True
    assert yolo_eligible("/models/ivap_th_ppe_core_v1.pt", False) is True
    assert yolo_eligible("ppe_helmet.pt", False) is False
