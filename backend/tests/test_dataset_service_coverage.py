"""Service coverage: dataset_service (DB + filesystem + Redis fakes)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.ai_studio import (
    Dataset,
    DatasetImage,
    DatasetVersion,
    TrainingJob,
    TrainingSweep,
)
from app.models.tenant import Company
from app.models.vision import AIModel
from app.schemas.ai_studio_schema import DatasetCreate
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
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_list_get_and_api_aggregates(tmp_path, monkeypatch):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)

    cid = uuid4()
    other_cid = uuid4()

    async with TestSessionLocal() as db:
        co = Company(
            id=cid,
            name="Co",
            slug=f"co-{uuid4().hex[:8]}",
            description="d",
        )
        db.add(co)
        other = Company(
            id=other_cid,
            name="Other",
            slug=f"oth-{uuid4().hex[:8]}",
            description="d",
        )
        db.add(other)
        await db.flush()

        stor = str(tmp_path / "ds1")
        ds_row = Dataset(
            id=uuid4(),
            company_id=cid,
            name="Alpha",
            description=None,
            category="det",
            image_count=0,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        await db.flush()

        db.add(
            TrainingJob(
                id=uuid4(),
                company_id=cid,
                dataset_id=ds_row.id,
                dataset_name_snapshot=ds_row.name,
                base_model="yolov8n.pt",
                status="completed",
                progress=100,
            )
        )
        db.add(
            TrainingJob(
                id=uuid4(),
                company_id=cid,
                dataset_id=ds_row.id,
                dataset_name_snapshot=ds_row.name,
                base_model="yolov8n.pt",
                status="running",
                progress=10,
            )
        )
        t0 = datetime.now(UTC) - timedelta(minutes=1)
        t1 = datetime.now(UTC)
        db.add(
            DatasetVersion(
                id=uuid4(),
                dataset_id=ds_row.id,
                version_label="v_a",
                storage_path=str(tmp_path / "ver_a"),
                image_count=1,
                manifest=None,
                created_at=t0,
            )
        )
        db.add(
            DatasetVersion(
                id=uuid4(),
                dataset_id=ds_row.id,
                version_label="v_b",
                storage_path=str(tmp_path / "ver_b"),
                image_count=2,
                manifest=None,
                created_at=t1,
            )
        )
        await db.commit()

        listed = await ds.list_datasets(db, None)
        assert any(r.id == ds_row.id for r in listed)
        tenant_list = await ds.list_datasets(db, cid)
        assert {r.id for r in tenant_list} == {ds_row.id}

        api_rows = await ds.list_datasets_for_api(db, cid)
        row = next(r for r in api_rows if r.id == ds_row.id)
        assert row.training_jobs_count == 2
        assert row.active_training_jobs_count == 1
        assert row.completed_training_jobs_count == 1
        assert row.versions_count == 2
        assert row.latest_version_label == "v_b"

        one = await ds.get_dataset(db, ds_row.id, cid)
        assert one.id == ds_row.id
        detail = await ds.get_dataset_for_api(db, ds_row.id, cid)
        assert detail.name == "Alpha"
        assert isinstance(detail.images, list)

        with pytest.raises(NotFoundException):
            await ds.get_dataset(db, ds_row.id, other_cid)


@pytest.mark.asyncio
async def test_create_dataset(monkeypatch, tmp_path):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.commit()

        created = await ds.create_dataset(
            db,
            DatasetCreate(name="New DS", description="x", category="safety"),
            cid,
        )
        await db.commit()
        assert created.name == "New DS"
        assert created.storage_path
        assert str(cid) in created.storage_path.replace("\\", "/")


@pytest.mark.asyncio
async def test_delete_dataset_blocks_and_success(tmp_path, monkeypatch):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()

    stor = str(tmp_path / "delme")
    ds_id = uuid4()

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()

        ds_row = Dataset(
            id=ds_id,
            company_id=cid,
            name="Del",
            description=None,
            category=None,
            image_count=0,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        await db.flush()
        db.add(
            TrainingJob(
                id=uuid4(),
                company_id=cid,
                dataset_id=ds_row.id,
                dataset_name_snapshot=ds_row.name,
                base_model="yolov8n.pt",
                status="queued",
                progress=0,
            )
        )
        await db.commit()

        with pytest.raises(BadRequestException) as ei:
            await ds.delete_dataset(db, ds_row.id, cid)
        assert "training" in ei.value.detail.lower()

        jobs = (
            (
                await db.execute(
                    select(TrainingJob).where(TrainingJob.dataset_id == ds_row.id)
                )
            )
            .scalars()
            .all()
        )
        for j in jobs:
            await db.delete(j)
        await db.commit()

        db.add(
            TrainingSweep(
                id=uuid4(),
                dataset_id=ds_row.id,
                base_model="yolov8n.pt",
                search_space={"lr": [0.01]},
                status="running",
            )
        )
        await db.commit()
        with pytest.raises(BadRequestException) as ei2:
            await ds.delete_dataset(db, ds_row.id, cid)
        assert "sweep" in ei2.value.detail.lower()

        sw = (
            await db.execute(
                select(TrainingSweep).where(TrainingSweep.dataset_id == ds_row.id)
            )
        ).scalar_one()
        await db.delete(sw)
        await db.commit()

    os.makedirs(stor, exist_ok=True)
    (Path(stor) / "marker.txt").write_text("x", encoding="utf-8")

    async with TestSessionLocal() as db:
        await ds.delete_dataset(db, ds_row.id, cid)
        await db.commit()

    assert not os.path.isdir(stor)
    async with TestSessionLocal() as db:
        assert await db.get(Dataset, ds_row.id) is None


@pytest.mark.asyncio
async def test_get_dataset_stats_warnings_and_splits(tmp_path, monkeypatch):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()

    stor = str(tmp_path / "yolo_tree")
    (tmp_path / "yolo_tree" / "train" / "images").mkdir(parents=True)
    (tmp_path / "yolo_tree" / "valid" / "images").mkdir(parents=True)
    (tmp_path / "yolo_tree" / "test" / "images").mkdir(parents=True)
    (tmp_path / "yolo_tree" / "train" / "images" / "a.jpg").write_bytes(b"1")
    (tmp_path / "yolo_tree" / "valid" / "images" / "b.jpg").write_bytes(b"1")
    (tmp_path / "yolo_tree" / "test" / "images" / "c.jpg").write_bytes(b"1")
    yaml_text = """names:
  - helmet
  - vest
train: train/images
val: valid/images
test: test/images
"""
    (tmp_path / "yolo_tree" / "data.yaml").write_text(yaml_text, encoding="utf-8")
    (tmp_path / "yolo_tree" / "train" / "labels").mkdir(parents=True)
    (tmp_path / "yolo_tree" / "train" / "labels" / "a.txt").write_text(
        "0 0.5 0.5 0.1 0.1\n", encoding="utf-8"
    )

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        ds_row = Dataset(
            id=uuid4(),
            company_id=cid,
            name="Stats",
            description=None,
            category=None,
            image_count=0,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        await db.flush()
        db.add(
            DatasetImage(
                id=uuid4(),
                dataset_id=ds_row.id,
                file_path=str(tmp_path / "orphan.jpg"),
                label=None,
                annotations=None,
            )
        )
        await db.commit()

        out = await ds.get_dataset_stats(db, ds_row.id, cid)
        assert out["train_count"] >= 1
        assert out["val_count"] >= 1
        assert out["test_count"] >= 1
        assert any("validation split" in w.lower() for w in out["warnings"]) is False
        assert any("samples" in w for w in out["warnings"])
        assert any("does not match" in w for w in out["warnings"])


@pytest.mark.asyncio
async def test_queue_auto_label_redis_paths(tmp_path, monkeypatch):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()
    model_id = uuid4()

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        stor = str(tmp_path / "al")
        ds_row = Dataset(
            id=uuid4(),
            company_id=cid,
            name="AL",
            description=None,
            category=None,
            image_count=1,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        db.add(
            DatasetImage(
                dataset_id=ds_row.id,
                file_path=str(tmp_path / "im.jpg"),
                label="i",
                annotations=None,
            )
        )
        db.add(
            AIModel(
                id=model_id,
                company_id=cid,
                name="m",
                model_type="yolo",
                file_path="/models/x.pt",
                version="1",
            )
        )
        await db.commit()

        redis_ok = AsyncMock()
        redis_ok.rpush = AsyncMock()
        r1 = await ds.queue_auto_label(
            db,
            dataset_id=ds_row.id,
            company_id=cid,
            ai_model_id=model_id,
            confidence_threshold=0.4,
            redis=redis_ok,
        )
        assert r1["status"] == "queued"
        redis_ok.rpush.assert_awaited_once()

        redis_bad = AsyncMock()
        redis_bad.rpush = AsyncMock(side_effect=RuntimeError("redis down"))
        r2 = await ds.queue_auto_label(
            db,
            dataset_id=ds_row.id,
            company_id=cid,
            ai_model_id=model_id,
            redis=redis_bad,
        )
        assert r2["job_id"]


@pytest.mark.asyncio
async def test_import_export_dataset_format(monkeypatch, tmp_path):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()

    from app.services.dataset_format_converters import (
        ConvertedAnnotation,
        ConvertResult,
    )

    def fake_convert_to_yolo(fmt: str, raw: bytes) -> ConvertResult:
        assert fmt.lower() == "coco"
        assert raw == b"z"
        return ConvertResult(
            classes=["a"],
            images=[
                ConvertedAnnotation(
                    image_relpath="shot.jpg",
                    annotations=[
                        {
                            "class_id": 0,
                            "label": "a",
                            "bbox": [0.1, 0.2, 0.3, 0.4],
                        }
                    ],
                    width=640,
                    height=480,
                )
            ],
        )

    def fake_convert_from_yolo(fmt: str, images, classes):
        assert fmt.lower() == "coco"
        return b"{}", "application/json"

    monkeypatch.setattr(
        "app.services.dataset_format_converters.convert_to_yolo", fake_convert_to_yolo
    )
    monkeypatch.setattr(
        "app.services.dataset_format_converters.convert_from_yolo",
        fake_convert_from_yolo,
    )

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        stor = str(tmp_path / "fmt")
        ds_row = Dataset(
            id=uuid4(),
            company_id=cid,
            name="Fmt",
            description=None,
            category=None,
            image_count=1,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        img_path = str(tmp_path / "fmt" / "images" / "shot.jpg")
        os.makedirs(os.path.dirname(img_path), exist_ok=True)
        Path(img_path).write_bytes(b"x")
        db.add(
            DatasetImage(
                dataset_id=ds_row.id,
                file_path=img_path,
                label="shot",
                annotations=None,
            )
        )
        await db.commit()

        imp = await ds.import_dataset_format(
            db,
            dataset_id=ds_row.id,
            company_id=cid,
            format_name="coco",
            file_bytes=b"z",
        )
        assert imp["matched_images"] == 1

        body, _mime, _fname = await ds.export_dataset_format(
            db, dataset_id=ds_row.id, company_id=cid, format_name="coco"
        )
        assert body == b"{}"


@pytest.mark.asyncio
async def test_update_image_annotations_and_copy_external(tmp_path, monkeypatch):
    root = str(tmp_path / "datasets")
    monkeypatch.setattr(ds, "_datasets_root", lambda: root)
    cid = uuid4()
    wrong_cid = uuid4()

    src = tmp_path / "ext.jpg"
    src.write_bytes(b"jpeg")

    ds_row_id = uuid4()

    async with TestSessionLocal() as db:
        db.add(
            Company(
                id=cid,
                name="Co",
                slug=f"co-{uuid4().hex[:8]}",
                description="d",
            )
        )
        db.add(
            Company(
                id=wrong_cid,
                name="W",
                slug=f"w-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        stor = str(tmp_path / "ann")
        ds_row = Dataset(
            id=ds_row_id,
            company_id=cid,
            name="Ann",
            description=None,
            category=None,
            image_count=0,
            storage_path=stor,
            status="ready",
        )
        db.add(ds_row)
        await db.flush()
        img = DatasetImage(
            dataset_id=ds_row.id,
            file_path=str(tmp_path / "ann" / "images" / "x.jpg"),
            label="x",
            annotations=None,
        )
        os.makedirs(os.path.dirname(img.file_path), exist_ok=True)
        Path(img.file_path).write_bytes(b"x")
        db.add(img)
        await db.commit()

        updated = await ds.update_image_annotations(
            db,
            image_id=img.id,
            company_id=cid,
            annotations=[
                {"class_id": 0, "class_name": "helmet", "bbox": [0.1, 0.1, 0.2, 0.2]}
            ],
            width=100,
            height=100,
        )
        assert updated.annotations is not None

        with pytest.raises(NotFoundException):
            await ds.update_image_annotations(
                db,
                image_id=img.id,
                company_id=wrong_cid,
                annotations=[],
            )

    async with TestSessionLocal() as db:
        img_row = await ds.copy_external_image_into_dataset(
            db,
            dataset_id=ds_row_id,
            company_id=cid,
            source_path=str(src),
            label="ext",
            suggested_annotations=[
                {"class_id": 1, "bbox": [0.0, 0.0, 1.0, 1.0]},
            ],
        )
        await db.commit()
        assert img_row.file_path
        assert os.path.isfile(img_row.file_path)
