"""Unit tests: model_files (รายชื่อ UI vs น้ำหนักบน disc)."""

from app.utils.model_files import (
    include_in_tenant_ai_model_list,
    is_ai_model_visible_in_ui,
    weight_file_exists_resolvable,
)


def test_insightface_buffalo_visible():
    assert is_ai_model_visible_in_ui("insightface", "buffalo_l") is True


def test_yolov8_missing_path_hidden():
    assert (
        is_ai_model_visible_in_ui("yolov8", "/app/models_store/nonexistent_file_xyz.pt")
        is False
    )


def test_tenant_list_shows_missing_weight_path():
    assert (
        include_in_tenant_ai_model_list(
            "yolov8", "/app/models_store/nonexistent_file_xyz.pt"
        )
        is True
    )


def test_resolvable_path_weight_exists(tmp_path, monkeypatch):
    from app.utils import model_files as mf

    p = tmp_path / "probe.pt"
    p.write_text("x")
    monkeypatch.setattr(mf, "_REPO_MODELS_DIR", tmp_path)
    assert weight_file_exists_resolvable("/app/models_store/probe.pt") is True
    assert is_ai_model_visible_in_ui("yolov8", "/app/models_store/probe.pt") is True
