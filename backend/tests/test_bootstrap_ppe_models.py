"""Tests for scripts.bootstrap_ppe_models (path + catalog checks)."""

from pathlib import Path

from scripts.bootstrap_ppe_models import (
    PPE_CORE_FILENAME,
    YOLOV8N_FILENAME,
    check_catalog,
    resolve_models_dir,
)


def test_resolve_models_dir_default_under_repo(tmp_path, monkeypatch):
    monkeypatch.delenv("MODELS_DIR", raising=False)
    monkeypatch.setattr(
        "scripts.bootstrap_ppe_models._repo_models_dir",
        lambda: tmp_path / "models",
    )

    class _Settings:
        MODELS_DIR = str(tmp_path / "missing_models_store")

    monkeypatch.setattr("app.core.config.get_settings", lambda: _Settings())
    assert resolve_models_dir(None) == (tmp_path / "models").resolve()


def test_check_catalog_reports_missing_and_present(tmp_path):
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / YOLOV8N_FILENAME).write_bytes(b"x" * 100)

    rows = {key: ok for key, ok, _ in check_catalog(models_dir)}
    assert rows["yolov8n"] is True
    assert rows["th_ppe_core"] is False
