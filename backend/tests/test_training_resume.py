"""Training resume: progress seeding from results.csv and API guards."""

import os
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.models.ai_studio import TrainingJob
from app.services.ai_studio_service import (
    effective_training_job_progress,
    training_job_last_checkpoint_path,
    training_job_resume_available,
)
from worker.yolo_train_runner import read_completed_epochs_from_run


def _bind_models_dir(monkeypatch: pytest.MonkeyPatch, path) -> None:
    """``get_settings()`` is cached — refresh after overriding ``MODELS_DIR``."""
    monkeypatch.setenv("MODELS_DIR", str(path))
    get_settings.cache_clear()


def test_read_completed_epochs_from_run(tmp_path):
    run_name = "abc123"
    run_dir = tmp_path / "_train_runs" / run_name
    run_dir.mkdir(parents=True)
    (run_dir / "results.csv").write_text(
        "epoch,train/box_loss\n"
        "42,1.0\n"
        "43,0.9\n"
        "44,0.8\n",
        encoding="utf-8",
    )
    assert read_completed_epochs_from_run(str(tmp_path), run_name) == 44


def test_read_completed_epochs_from_run_missing(tmp_path):
    assert read_completed_epochs_from_run(str(tmp_path), "missing") == 0


def test_training_job_resume_available_running_with_checkpoint(tmp_path, monkeypatch):
    _bind_models_dir(monkeypatch, tmp_path)
    job_id = uuid4()
    weights = tmp_path / "_train_runs" / job_id.hex / "weights"
    weights.mkdir(parents=True)
    (weights / "last.pt").write_bytes(b"stub")

    job = TrainingJob(
        id=job_id,
        company_id=uuid4(),
        dataset_id=uuid4(),
        base_model="yolov8n.pt",
        status="running",
        progress=88,
    )
    assert training_job_resume_available(job) is True
    assert os.path.isfile(training_job_last_checkpoint_path(job_id))


def test_effective_training_job_progress_from_csv(tmp_path, monkeypatch):
    _bind_models_dir(monkeypatch, tmp_path)
    job_id = uuid4()
    run_dir = tmp_path / "_train_runs" / job_id.hex
    run_dir.mkdir(parents=True)
    (run_dir / "results.csv").write_text("epoch,loss\n44,0.1\n", encoding="utf-8")

    job = TrainingJob(
        id=job_id,
        company_id=uuid4(),
        dataset_id=uuid4(),
        base_model="yolov8n.pt",
        status="running",
        progress=0,
        config={"epochs": 50},
    )
    assert effective_training_job_progress(job) == 88
