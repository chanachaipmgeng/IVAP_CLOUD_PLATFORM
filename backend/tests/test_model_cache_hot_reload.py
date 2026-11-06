"""ทดสอบเส้นทาง hot_reload ของ model_cache (ไม่โหลดโมเดลจริง)."""

from worker.config import WorkerSettings
from worker.model_cache import hot_reload_models_if_idle


def test_hot_reload_skipped_when_pipelines_active():
    s = WorkerSettings(DATABASE_URL="sqlite:///./_unused_worker.db")
    assert (
        hot_reload_models_if_idle(s, active_pipelines=1, active_previews=0)
        == "skipped_pipelines"
    )


def test_hot_reload_skipped_when_previews_active():
    s = WorkerSettings(DATABASE_URL="sqlite:///./_unused_worker.db")
    assert (
        hot_reload_models_if_idle(s, active_pipelines=0, active_previews=1)
        == "skipped_previews"
    )


def test_hot_reload_skipped_when_face_enroll_active():
    s = WorkerSettings(DATABASE_URL="sqlite:///./_unused_worker.db")
    assert (
        hot_reload_models_if_idle(
            s,
            active_pipelines=0,
            active_previews=0,
            active_face_enroll_jobs=1,
        )
        == "skipped_face_enroll"
    )


def test_hot_reload_skipped_when_playground_active():
    s = WorkerSettings(DATABASE_URL="sqlite:///./_unused_worker.db")
    assert (
        hot_reload_models_if_idle(
            s,
            active_pipelines=0,
            active_previews=0,
            active_playground_jobs=1,
        )
        == "skipped_playground"
    )
