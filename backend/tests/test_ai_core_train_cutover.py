"""AI_CORE_TRAIN handoff flags and stub-backend failure."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from ivap_vision import ai_core_train


def test_train_disabled_without_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    monkeypatch.setenv("AI_CORE_TRAIN", "true")
    assert ai_core_train.ai_core_train_enabled() is False


def test_train_enabled_when_registry_and_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_TRAIN", "true")
    assert ai_core_train.ai_core_train_enabled() is True


def test_train_opt_out_for_local_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_TRAIN", "false")
    assert ai_core_train.ai_core_train_enabled() is False


def test_stub_completed_job_without_artifact_fails(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    dataset = tmp_path / "ds"
    dataset.mkdir()
    (dataset / "data.yaml").write_text("path: .\n", encoding="utf-8")

    stage = MagicMock(status_code=201)
    stage.json.return_value = {"datasetUri": "stage://abc"}
    created = MagicMock(status_code=201)
    created.json.return_value = {"jobId": "job123456789", "status": "queued"}
    polled = MagicMock(status_code=200)
    polled.json.return_value = {
        "jobId": "job123456789",
        "status": "completed",
        "metrics": {"backend": "stub"},
    }
    artifact = MagicMock(status_code=404, content=b"", text="missing")

    client = MagicMock()
    client.post.side_effect = [stage, created]
    client.get.side_effect = [polled, artifact]
    client.__enter__.return_value = client
    client.__exit__.return_value = False

    with patch.object(ai_core_train, "_client", return_value=client):
        with pytest.raises(ai_core_train.CoreTrainError, match="TRAIN_BACKEND=stub"):
            ai_core_train.run_core_training_sync(
                storage=str(dataset),
                model_key="ivap_demo",
                epochs=1,
                imgsz=640,
                dest_weights=str(tmp_path / "out.pt"),
            )
