"""Service coverage: ai_studio_service helpers + job paths (fakes / tmp)."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.core.exceptions import BadRequestException
from app.models.ai_studio import Dataset, TrainingJob
from app.models.tenant import Company
from app.services import ai_studio_service as aist
from app.services import dataset_service as ds


def _load_test_session_local():
    try:
        from tests.conftest import TestSessionLocal as _T
    except ImportError:  # pragma: no cover
        import importlib.util

        path = Path(__file__).resolve().parent / "conftest.py"
        spec = importlib.util.spec_from_file_location("_ivap_conftest", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _T = mod.TestSessionLocal
    return _T


TestSessionLocal = _load_test_session_local()


@pytest.fixture(autouse=True)
def _settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_video_temp_suffix():
    assert aist._video_temp_suffix("x.MOV", None) == ".mov"
    assert aist._video_temp_suffix(None, "video/webm; charset=utf-8") == ".webm"
    assert aist._video_temp_suffix("n.txt", "text/plain") == ".mp4"


def test_safe_rmtree_file_and_dir(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    (d / "f.txt").write_text("a")
    aist._safe_rmtree(str(d))
    assert not d.exists()

    f = tmp_path / "single.txt"
    f.write_text("b")
    aist._safe_rmtree(str(f))
    assert not f.exists()


def test_effective_training_job_progress_non_running():
    j = SimpleNamespace(status="failed", progress=5, id=uuid4(), config={})
    assert aist.effective_training_job_progress(j) == 5  # type: ignore[arg-type]


def test_training_progress_from_run_csv_monkeypatch(monkeypatch):
    j = TrainingJob(
        id=uuid4(),
        company_id=uuid4(),
        dataset_id=uuid4(),
        base_model="yolov8n.pt",
        status="running",
        progress=0,
        config={"epochs": 10},
    )

    def fake_read(_models_dir: str, run_name: str) -> int:
        return 5

    monkeypatch.setattr("worker.yolo_train_runner.read_completed_epochs_from_run", fake_read)
    pct = aist._training_progress_from_run_csv(j)
    assert pct == 50  # min(99, 5/10*100)


def test_build_training_job_response_variants():
    ds_id = uuid4()
    job = TrainingJob(
        id=uuid4(),
        company_id=uuid4(),
        dataset_id=ds_id,
        dataset_name_snapshot="Snap",
        dataset_version_label_snapshot="v1",
        base_model="yolov8n.pt",
        status="completed",
        progress=100,
        config={},
        created_at=datetime.now(UTC),
    )
    r1 = aist.build_training_job_response(job)
    assert r1.dataset_name == "Snap"

    job2 = TrainingJob(
        id=uuid4(),
        company_id=uuid4(),
        dataset_id=None,
        dataset_name_snapshot="Orphan",
        base_model="yolov8n.pt",
        status="completed",
        progress=100,
        config={},
        created_at=datetime.now(UTC),
    )
    r2 = aist.build_training_job_response(job2, dataset_name="FromRelOverride")
    assert r2.dataset_name == "FromRelOverride"

    job3 = TrainingJob(
        id=uuid4(),
        company_id=uuid4(),
        dataset_id=None,
        dataset_name_snapshot="X",
        base_model="yolov8n.pt",
        status="completed",
        progress=100,
        config={},
        created_at=datetime.now(UTC),
    )
    r3 = aist.build_training_job_response(job3)
    assert r3.dataset_removed is True


@pytest.mark.asyncio
async def test_wait_playground_worker_result_success_and_error():
    class _Redis:
        def __init__(self, payload, raw_bytes=True, del_exc=False):
            self._payload = payload
            self._raw = raw_bytes
            self._del_exc = del_exc

        async def get(self, _k):
            return self._payload if self._raw else self._payload

        async def delete(self, _k):
            if self._del_exc:
                raise RuntimeError("del")

    good = await aist._wait_playground_worker_result(
        _Redis(json.dumps({"boxes": []}).encode()),
        "jid",
        str(Path("/tmp/nope")),
        0.2,
    )
    assert "boxes" in good

    with pytest.raises(BadRequestException):
        await aist._wait_playground_worker_result(
            _Redis(json.dumps({"error": "bad"}).encode()),
            "jid2",
            str(Path("/tmp/nope2")),
            0.2,
        )

    await aist._wait_playground_worker_result(
        _Redis(json.dumps({"ok": 1}).encode(), del_exc=True),
        "jid3",
        str(Path("/tmp/nope3")),
        0.2,
    )


@pytest.mark.asyncio
async def test_run_playground_inference_via_worker_without_db_branch(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(aist, "PLAYGROUND_DIR", str(tmp_path / "pg"))

    async def fake_wait(_r, _jid, _p, _t):
        return {"processing_time_ms": 50.0}

    monkeypatch.setattr(aist, "_wait_playground_worker_result", fake_wait)

    redis = AsyncMock()
    redis.rpush = AsyncMock()

    out = await aist.run_playground_inference_via_worker(
        redis, b"img", "algo", 0.5, model_path=None, db=None, company_id=None
    )
    assert "job_id" in out
    assert "queue_wait_ms" in out
    redis.rpush.assert_awaited_once()


@pytest.mark.asyncio
async def test_enqueue_cancel_resume_delete_training_job(tmp_path, monkeypatch):
    models = tmp_path / "models"
    models.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(models))
    get_settings.cache_clear()

    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)

    jid = uuid4()
    cid = uuid4()

    async with TestSessionLocal() as db:
        db.add(Company(id=cid, name="T", slug=f"t-{uuid4().hex[:8]}", description="d"))
        await db.flush()
        stor = str(tmp_path / "dstor")
        Path(stor).mkdir(parents=True)
        drow = Dataset(
            id=uuid4(),
            company_id=cid,
            name="D",
            storage_path=stor,
            status="ready",
            image_count=0,
        )
        db.add(drow)
        await db.flush()
        job = TrainingJob(
            id=jid,
            company_id=cid,
            dataset_id=drow.id,
            dataset_name_snapshot=drow.name,
            base_model="yolov8n.pt",
            status="queued",
            progress=0,
            config={},
        )
        db.add(job)
        await db.commit()

    redis = AsyncMock()
    redis.rpush = AsyncMock()
    async with TestSessionLocal() as db:
        j = await aist.get_training_job(db, jid, cid)
        await aist.enqueue_training_job(j, redis)
        redis.rpush.assert_awaited()

    async with TestSessionLocal() as db:
        cancelled = await aist.cancel_training_job(db, jid, cid)
        await db.commit()
        assert cancelled.status == "failed"

    weights = models / "_train_runs" / jid.hex / "weights"
    weights.mkdir(parents=True)
    (weights / "last.pt").write_bytes(b"pt")

    async with TestSessionLocal() as db:
        resumed = await aist.resume_training_job(db, jid, cid)
        assert resumed.status == "queued"

    monkeypatch.setattr(
        "app.services.training_run_artifacts_service.training_job_artifact_dir",
        lambda job_id: str(tmp_path / "artifacts" / str(job_id)),
    )
    monkeypatch.setattr(
        aist,
        "training_job_run_dir",
        lambda job_id: str(tmp_path / "runs" / job_id.hex),
    )
    art = tmp_path / "artifacts" / str(jid)
    art.mkdir(parents=True)
    runs = tmp_path / "runs" / jid.hex
    runs.mkdir(parents=True)

    async with TestSessionLocal() as db:
        j = await aist.get_training_job(db, jid, cid)
        j.status = "failed"
        j.result_model_path = None
        await db.commit()

    async with TestSessionLocal() as db:
        await aist.delete_training_job(
            db, jid, cid, delete_artifacts=True, delete_weights=False
        )

    async with TestSessionLocal() as db:
        assert await db.get(TrainingJob, jid) is None


@pytest.mark.asyncio
async def test_resume_training_job_guards(tmp_path, monkeypatch):
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "m"))
    get_settings.cache_clear()
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)

    cid = uuid4()
    jid = uuid4()

    async with TestSessionLocal() as db:
        db.add(Company(id=cid, name="G", slug=f"g-{uuid4().hex[:8]}", description="d"))
        await db.flush()
        stor = str(tmp_path / "s")
        Path(stor).mkdir()
        ds_row = Dataset(
            id=uuid4(),
            company_id=cid,
            name="DS",
            storage_path=stor,
            status="ready",
            image_count=0,
        )
        db.add(ds_row)
        db.add(
            TrainingJob(
                id=jid,
                company_id=cid,
                dataset_id=ds_row.id,
                base_model="yolov8n.pt",
                status="completed",
                progress=100,
                config={},
            )
        )
        await db.commit()
        with pytest.raises(BadRequestException) as ei:
            await aist.resume_training_job(db, jid, cid)
        assert "completed" in ei.value.detail.lower()

    jid2 = uuid4()
    async with TestSessionLocal() as db:
        db.add(
            TrainingJob(
                id=jid2,
                company_id=cid,
                dataset_id=ds_row.id,
                base_model="yolov8n.pt",
                status="failed",
                progress=0,
                config={},
            )
        )
        await db.commit()
        with pytest.raises(BadRequestException) as ei2:
            await aist.resume_training_job(db, jid2, cid)
        assert "checkpoint" in ei2.value.detail.lower()
