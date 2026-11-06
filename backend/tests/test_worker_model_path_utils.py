"""Worker model_path_utils — no GPU."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from worker import model_path_utils as mpu


def test_resolve_model_path(monkeypatch, tmp_path):
    settings = SimpleNamespace(
        MODELS_DIR=str(tmp_path / "models"), YOLO_CACHE_DIR=str(tmp_path / "yolo")
    )
    monkeypatch.setattr(mpu, "get_worker_settings", lambda: settings)

    assert mpu.resolve_model_path(None) is None
    assert mpu.resolve_model_path("  ") is None
    assert mpu.resolve_model_path("/models/ppe.pt") == str(
        tmp_path / "models" / "ppe.pt"
    )
    assert mpu.resolve_model_path("/app/models/x.pt") == str(
        tmp_path / "models" / "x.pt"
    )
    assert mpu.resolve_model_path("relative.pt") == "relative.pt"


def test_insightface_bundle_name():
    assert mpu.insightface_bundle_name(None) is None
    assert mpu.insightface_bundle_name("") is None
    assert mpu.insightface_bundle_name("/models/buffalo_l") == "buffalo_l"
    assert mpu.insightface_bundle_name("/app/models/buffalo_l/") == "buffalo_l"
    assert mpu.insightface_bundle_name("buffalo_l") == "buffalo_l"
    with patch("os.path.isabs", return_value=True):
        assert mpu.insightface_bundle_name(r"C:\models\buffalo_l") is not None


def test_canonical_yolo_weights_path(monkeypatch, tmp_path):
    cache = tmp_path / "cache"
    settings = SimpleNamespace(
        MODELS_DIR=str(tmp_path / "models"), YOLO_CACHE_DIR=str(cache)
    )
    monkeypatch.setattr(mpu, "get_worker_settings", lambda: settings)

    default = mpu.canonical_yolo_weights_path(None)
    assert default.endswith("yolov8n.pt")
    assert cache.exists()
    assert mpu.canonical_yolo_weights_path("yolov8n.pt").endswith("yolov8n.pt")
    assert mpu.canonical_yolo_weights_path("") == default

    abs_path = tmp_path / "custom" / "w.pt"
    out = mpu.canonical_yolo_weights_path(str(abs_path))
    assert out == str(abs_path.resolve()) if abs_path.is_absolute() else out
    assert (tmp_path / "custom").exists()
