"""Unit tests for soak_pipelines.evaluate_sample (no live API)."""

from __future__ import annotations

from scripts.soak_pipelines import evaluate_sample


def test_evaluate_sample_all_healthy():
    samples = [
        {
            "pipeline_id": "a",
            "ok": True,
            "db_status": "running",
            "worker_heartbeat": True,
            "fps": 6.0,
        },
        {
            "pipeline_id": "b",
            "ok": True,
            "status": "running",
            "worker_heartbeat": True,
            "pipeline_fps": 5.5,
        },
    ]
    assert evaluate_sample(samples, min_fps=1.0, require_heartbeat=True) == []


def test_evaluate_sample_flags_low_fps_and_missing_heartbeat():
    samples = [
        {
            "pipeline_id": "low",
            "ok": True,
            "db_status": "running",
            "worker_heartbeat": True,
            "fps": 0.2,
        },
        {
            "pipeline_id": "dead",
            "ok": True,
            "db_status": "running",
            "worker_heartbeat": False,
            "fps": 6,
        },
    ]
    fails = evaluate_sample(samples, min_fps=1.0, require_heartbeat=True)
    assert any("low" in f and "fps" in f for f in fails)
    assert any("dead" in f and "heartbeat" in f for f in fails)


def test_evaluate_sample_http_error():
    samples = [{"pipeline_id": "x", "ok": False, "status_code": 503}]
    fails = evaluate_sample(samples, min_fps=1.0, require_heartbeat=True)
    assert fails and "503" in fails[0]
