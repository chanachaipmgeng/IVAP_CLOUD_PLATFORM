"""DoD: platform model health must flag a missing .pt weight file (kanban dod-3).

`check_platform_models_health()` checks each catalog model's weight file on disk
and reports `exists` per item plus an overall `all_healthy`. These tests pin
that contract so a regression (e.g. silently reporting healthy) is caught.
"""

import app.services.platform_model_health as health_mod


def _catalog_entry(key: str, path: str) -> dict:
    return {
        "key": key,
        "name": f"Model {key}",
        "file_path": path,
        "model_type": "yolov8",
        "algorithm_code": None,
        "version": "v1",
        "config": None,
    }


def test_health_flags_missing_weight(monkeypatch, tmp_path):
    present = tmp_path / "present.pt"
    present.write_bytes(b"weights")
    missing = tmp_path / "gone.pt"  # never created

    monkeypatch.setattr(
        health_mod,
        "PLATFORM_MODEL_CATALOG",
        [
            _catalog_entry("present", str(present)),
            _catalog_entry("missing", str(missing)),
        ],
    )

    summary = health_mod.check_platform_models_health()

    assert summary.all_healthy is False
    by_key = {m.catalog_key: m for m in summary.models}
    assert by_key["present"].exists is True
    assert by_key["missing"].exists is False


def test_health_all_present_is_healthy(monkeypatch, tmp_path):
    f = tmp_path / "ok.pt"
    f.write_bytes(b"weights")

    monkeypatch.setattr(
        health_mod, "PLATFORM_MODEL_CATALOG", [_catalog_entry("ok", str(f))]
    )

    summary = health_mod.check_platform_models_health()

    assert summary.all_healthy is True
    assert all(m.exists for m in summary.models)


def test_health_empty_path_is_missing(monkeypatch):
    monkeypatch.setattr(
        health_mod, "PLATFORM_MODEL_CATALOG", [_catalog_entry("blank", "")]
    )

    summary = health_mod.check_platform_models_health()

    assert summary.all_healthy is False
    assert summary.models[0].exists is False
