"""Tests การตัดสินใจ route YOLO ไป Triton (worker/triton_client.yolo_eligible).

Triton โฮสต์ YOLO weight เดียว (โมเดล ``yolov8``) — detector ที่ใช้ custom /
platform weight หรือเปิด tracking ต้องรัน local เสมอ ไม่งั้นได้ผลจากคนละโมเดล.
"""

from __future__ import annotations

from worker.triton_client import yolo_eligible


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
