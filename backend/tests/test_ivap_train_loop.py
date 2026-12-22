"""IVAP train loop: class names, dataset versions, promote class_list."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_studio import TrainingJob
from app.models.algorithm import AlgorithmDefinition
from app.models.tenant import Company
from app.models.user import User
from ivap_vision.ai_core_train import _zip_dataset
from ivap_vision.yolo_train_runner import find_data_yaml
from tests.conftest import get_auth_headers
from worker.training_worker import training_job_storage_path


def _yolo_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "data.yaml",
            "train: train/images\nval: valid/images\nnc: 1\nnames: ['fire']\n",
        )
        zf.writestr("train/images/p.jpg", b"\xff\xd8\xff" + b"\x00" * 32)
        zf.writestr("train/labels/p.txt", "0 0.5 0.5 0.2 0.2\n")
        zf.writestr("valid/images/p.jpg", b"\xff\xd8\xff" + b"\x00" * 32)
        zf.writestr("valid/labels/p.txt", "0 0.5 0.5 0.2 0.2\n")
    return buf.getvalue()


async def _dataset_with_zip(
    client: AsyncClient,
    headers: dict,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> str:
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    created = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Train Loop", "category": "detection"},
    )
    assert created.status_code == 201
    ds_id = created.json()["id"]
    uploaded = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={"file": ("export.zip", _yolo_zip(), "application/zip")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["image_count"] == 2
    return ds_id


@pytest.mark.asyncio
async def test_zip_reindexes_images_and_persists_classes(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    headers = get_auth_headers(company_admin_user)
    ds_id = await _dataset_with_zip(client, headers, monkeypatch, tmp_path)

    detail = await client.get(f"/api/v1/ai-studio/datasets/{ds_id}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["images"]) == 2
    image_id = detail.json()["images"][0]["id"]
    image_file = await client.get(
        f"/api/v1/ai-studio/dataset-images/{image_id}/file", headers=headers
    )
    assert image_file.status_code == 200
    assert image_file.content

    classes = await client.get(
        f"/api/v1/ai-studio/datasets/{ds_id}/classes", headers=headers
    )
    assert classes.status_code == 200
    assert classes.json()["names"] == ["fire"]

    updated = await client.put(
        f"/api/v1/ai-studio/datasets/{ds_id}/classes",
        headers=headers,
        json={"names": ["helmet", "vest"]},
    )
    assert updated.status_code == 200
    assert updated.json()["names"] == ["helmet", "vest"]

    again = await client.get(
        f"/api/v1/ai-studio/datasets/{ds_id}/classes", headers=headers
    )
    assert again.json()["names"] == ["helmet", "vest"]


@pytest.mark.asyncio
async def test_snapshot_and_train_selected_version(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    headers = get_auth_headers(company_admin_user)
    ds_id = await _dataset_with_zip(client, headers, monkeypatch, tmp_path)
    await client.put(
        f"/api/v1/ai-studio/datasets/{ds_id}/classes",
        headers=headers,
        json={"names": ["helmet", "vest"]},
    )
    snap = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/versions",
        headers=headers,
        json={"source": "manual"},
    )
    assert snap.status_code == 201
    version_id = snap.json()["id"]
    assert snap.json()["image_count"] == 2
    assert "versions" in snap.json()["storage_path"].replace("\\", "/")

    versions = await client.get(
        f"/api/v1/ai-studio/datasets/{ds_id}/versions", headers=headers
    )
    assert versions.status_code == 200
    assert any(row["id"] == version_id for row in versions.json())

    job = await client.post(
        "/api/v1/ai-studio/train",
        headers=headers,
        json={
            "dataset_id": ds_id,
            "dataset_version_id": version_id,
            "base_model": "yolov8n.pt",
            "config": {"epochs": 1, "batch_size": 1, "imgsz": 320},
        },
    )
    assert job.status_code == 201, job.text
    body = job.json()
    assert body["dataset_version_id"] == version_id
    assert body["class_list"] == ["helmet", "vest"]


def _yolo_zip_named(stem: str, class_name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "data.yaml",
            f"train: train/images\nval: valid/images\nnc: 1\nnames: ['{class_name}']\n",
        )
        zf.writestr(
            f"train/images/{stem}.jpg", b"\xff\xd8\xff" + stem.encode() + b"\x00" * 16
        )
        zf.writestr(f"train/labels/{stem}.txt", "0 0.5 0.5 0.2 0.2\n")
        zf.writestr(
            f"valid/images/{stem}.jpg", b"\xff\xd8\xff" + stem.encode() + b"\x00" * 16
        )
        zf.writestr(f"valid/labels/{stem}.txt", "0 0.5 0.5 0.2 0.2\n")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_restore_dataset_version_replaces_working_copy(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    headers = get_auth_headers(company_admin_user)
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    created = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Restore Loop", "category": "detection"},
    )
    assert created.status_code == 201
    ds_id = created.json()["id"]
    uploaded = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={
            "file": ("first.zip", _yolo_zip_named("keep", "fire"), "application/zip")
        },
    )
    assert uploaded.status_code == 201

    snap = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/versions",
        headers=headers,
        json={"source": "manual"},
    )
    assert snap.status_code == 201
    version_id = snap.json()["id"]
    version_path = Path(snap.json()["storage_path"])

    changed = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={
            "file": ("second.zip", _yolo_zip_named("later", "smoke"), "application/zip")
        },
    )
    assert changed.status_code == 201

    before = await client.get(f"/api/v1/ai-studio/datasets/{ds_id}", headers=headers)
    assert before.status_code == 200
    working_names = {Path(img["file_path"]).name for img in before.json()["images"]}
    assert "later.jpg" in working_names

    restored = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/versions/{version_id}/restore",
        headers=headers,
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["id"] == version_id

    after = await client.get(f"/api/v1/ai-studio/datasets/{ds_id}", headers=headers)
    assert after.status_code == 200
    restored_names = {Path(img["file_path"]).name for img in after.json()["images"]}
    assert "keep.jpg" in restored_names
    assert "later.jpg" not in restored_names
    assert after.json()["image_count"] == snap.json()["image_count"]

    classes = await client.get(
        f"/api/v1/ai-studio/datasets/{ds_id}/classes", headers=headers
    )
    assert classes.status_code == 200
    assert classes.json()["names"] == ["fire"]

    versions = await client.get(
        f"/api/v1/ai-studio/datasets/{ds_id}/versions", headers=headers
    )
    assert versions.status_code == 200
    sources = [(row.get("manifest") or {}).get("source") for row in versions.json()]
    assert "pre_restore" in sources
    assert version_path.is_dir()
    assert (version_path / "train" / "images" / "keep.jpg").is_file()
    # Original version folder stays on disk after restore.
    assert not (version_path / "train" / "images" / "later.jpg").exists()


def test_zip_dataset_skips_versions_folder(tmp_path: Path):
    root = tmp_path / "ds"
    (root / "train" / "images").mkdir(parents=True)
    (root / "versions" / "v_old" / "train").mkdir(parents=True)
    (root / "data.yaml").write_text("nc: 1\nnames: ['a']\n", encoding="utf-8")
    (root / "train" / "images" / "a.jpg").write_bytes(b"img")
    (root / "versions" / "v_old" / "train" / "secret.txt").write_text(
        "nope", encoding="utf-8"
    )
    zip_path = _zip_dataset(str(root))
    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        assert "data.yaml" in names
        assert "train/images/a.jpg" in names
        assert not any(name.startswith("versions/") for name in names)
    finally:
        zip_path.unlink(missing_ok=True)


def test_find_data_yaml_skips_versions(tmp_path: Path):
    root = tmp_path / "ds"
    (root / "versions" / "v_old").mkdir(parents=True)
    (root / "versions" / "v_old" / "data.yaml").write_text("nc: 1\n", encoding="utf-8")
    (root / "data.yaml").write_text("nc: 2\nnames: ['a','b']\n", encoding="utf-8")
    found = find_data_yaml(str(root))
    assert found is not None
    assert Path(found).resolve() == (root / "data.yaml").resolve()


def test_worker_prefers_dataset_version_path():
    job = SimpleNamespace(
        dataset_version=SimpleNamespace(storage_path="/data/ds/versions/v_1"),
        dataset=SimpleNamespace(storage_path="/data/ds"),
    )
    assert training_job_storage_path(job) == "/data/ds/versions/v_1"


@pytest.mark.asyncio
async def test_promote_stores_class_list(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    from app.models.ai_studio import Dataset

    ds = Dataset(
        id=uuid4(),
        company_id=test_company.id,
        name="Promote DS",
        description="For testing",
        category="object_detection",
        image_count=0,
        status="ready",
    )
    job_id = uuid4()
    job = TrainingJob(
        id=job_id,
        company_id=test_company.id,
        dataset_id=ds.id,
        dataset_name_snapshot=ds.name,
        base_model="yolov8n.pt",
        status="completed",
        progress=100,
        result_model_path=f"/app/models_store/custom_{job_id.hex[:8]}.pt",
        metrics={"__class_names__": ["Fire", "Smoke"], "metrics/mAP50(B)": 0.5},
    )
    db_session.add(ds)
    db_session.add(
        AlgorithmDefinition(
            code="smoke_alarm_loop",
            name="Smoke Alarm Loop",
            category="fire_hazard",
            description="Test",
            model_type="yolov8",
            is_active=True,
        )
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-studio/train/{job_id}/promote",
        headers=headers,
        json={
            "name": "Promoted Classes",
            "algorithm_code": "smoke_alarm_loop",
            "model_type": "yolov8",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["class_list"] == ["Fire", "Smoke"]
    assert body["config"]["classes"] == ["Fire", "Smoke"]
