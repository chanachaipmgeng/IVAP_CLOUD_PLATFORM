"""Tests การตัดสินใจ route YOLO ไป Triton (worker/triton_client.yolo_eligible).

Triton โฮสต์ YOLO ผ่าน allowlist ``TRITON_YOLO_WEIGHTS`` (หรือ weight เดียว
``TRITON_YOLO_WEIGHT``). Tracking ต้องรัน local เสมอ. PPE ต้อง export โมเดล
แยก (dims ≠ 84) ก่อนใส่ basename ลง allowlist.
"""

from __future__ import annotations

from worker.triton_client import triton_yolo_model_name, yolo_eligible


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
    monkeypatch.delenv("TRITON_YOLO_WEIGHTS", raising=False)
    assert yolo_eligible("/weights/yolov8s.pt", False) is True
    assert yolo_eligible("yolov8n.pt", False) is False


def test_multi_weight_allowlist_includes_ppe(monkeypatch):
    monkeypatch.setenv(
        "TRITON_YOLO_WEIGHTS",
        "yolov8n.pt,ivap_th_ppe_core_v1.pt",
    )
    assert yolo_eligible("yolov8n.pt", False) is True
    assert yolo_eligible("/app/models_store/ivap_th_ppe_core_v1.pt", False) is True
    assert yolo_eligible("best.pt", False) is False
    assert yolo_eligible("ivap_th_ppe_core_v1.pt", True) is False  # tracking


def test_triton_yolo_model_name_mapping(monkeypatch):
    monkeypatch.delenv("TRITON_YOLO_WEIGHTS", raising=False)
    monkeypatch.setenv("TRITON_YOLO_WEIGHT", "yolov8n.pt")
    assert triton_yolo_model_name("yolov8n.pt") == "yolov8"
    assert triton_yolo_model_name(None) == "yolov8"
    assert triton_yolo_model_name("/models/ivap_th_ppe_core_v1.pt") == "ivap_th_ppe_core_v1"
