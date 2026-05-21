import io
import zipfile

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.models.user import User
from app.models.ai_studio import Dataset, TrainingJob
from app.models.tenant import Company
from tests.conftest import get_auth_headers


async def _create_dataset(db_session: AsyncSession, company: Company) -> Dataset:
    ds = Dataset(
        id=uuid4(),
        company_id=company.id,
        name="Test Dataset",
        description="For testing",
        category="object_detection",
        image_count=0,
        status="ready",
    )
    db_session.add(ds)
    await db_session.commit()
    await db_session.refresh(ds)
    return ds


# ── Datasets ──

@pytest.mark.asyncio
async def test_create_dataset(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "My Dataset", "category": "safety"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Dataset"
    assert data["company_id"] is not None


@pytest.mark.asyncio
async def test_list_datasets(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-studio/datasets", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_dataset_detail(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.get(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Test Dataset"


@pytest.mark.asyncio
async def test_delete_dataset(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.delete(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_delete_dataset_after_completed_training(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    job = TrainingJob(
        id=uuid4(),
        company_id=test_company.id,
        dataset_id=ds.id,
        dataset_name_snapshot=ds.name,
        base_model="yolov8n.pt",
        status="completed",
        progress=100,
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.delete(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 204

    list_jobs = await client.get("/api/v1/ai-studio/train", headers=headers)
    assert list_jobs.status_code == 200
    row = next(j for j in list_jobs.json() if j["id"] == str(job.id))
    assert row["dataset_id"] is None
    assert row["dataset_name"] == "Test Dataset"
    assert row["dataset_removed"] is True


@pytest.mark.asyncio
async def test_delete_dataset_blocked_while_training_running(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    job = TrainingJob(
        id=uuid4(),
        company_id=test_company.id,
        dataset_id=ds.id,
        dataset_name_snapshot=ds.name,
        base_model="yolov8n.pt",
        status="running",
        progress=10,
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.delete(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 400
    assert "queued or running" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_dataset_forbidden_for_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Blocked"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_dataset_no_auth(client: AsyncClient):
    response = await client.post(
        "/api/v1/ai-studio/datasets", json={"name": "No Auth"}
    )
    assert response.status_code == 401


# ── Training Jobs ──

@pytest.mark.asyncio
async def test_list_training_jobs(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-studio/train", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_list_training_jobs_no_auth(client: AsyncClient):
    response = await client.get("/api/v1/ai-studio/train")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_upload_yolo_zip(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Zip DS", "category": "detection"},
    )
    assert create.status_code == 201
    ds_id = create.json()["id"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "data.yaml",
            "train: train/images\nval: valid/images\ntest: test/images\nnc: 1\nnames: ['a']\n",
        )
        zf.writestr("train/images/p.jpg", b"\xff\xd8\xff" + b"\x00" * 32)
        zf.writestr("train/labels/p.txt", "0 0.5 0.5 1 1\n")
    zip_bytes = buf.getvalue()

    response = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={"file": ("export.zip", zip_bytes, "application/zip")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["extracted_files"] >= 3
    assert data["image_count"] == 1

    detail = await client.get(f"/api/v1/ai-studio/datasets/{ds_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["image_count"] == 1


@pytest.mark.asyncio
async def test_upload_yolo_zip_rejects_path_traversal(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Zip Bad", "category": "detection"},
    )
    ds_id = create.json()["id"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # Path resolves outside dataset storage → must reject (zip-slip)
        zf.writestr("../../../evil.txt", b"x")
    response = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={"file": ("bad.zip", buf.getvalue(), "application/zip")},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_yolo_zip_rejects_oversize(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    import app.services.dataset_service as ds

    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    monkeypatch.setattr(ds, "DATASET_ZIP_MAX_BYTES", 64)

    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Zip Size", "category": "detection"},
    )
    ds_id = create.json()["id"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("data.yaml", "train: train\nval: val\nnc: 1\nnames: ['a']\n")
        zf.writestr("train/x.jpg", b"\xff\xd8\xff" + b"\x00" * 128)
    response = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={"file": ("big.zip", buf.getvalue(), "application/zip")},
    )
    assert response.status_code == 400
    assert "too large" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_upload_yolo_zip_requires_zip_extension(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    monkeypatch.setenv("DATASETS_DIR", str(tmp_path))
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Zip Ext", "category": "detection"},
    )
    ds_id = create.json()["id"]
    response = await client.post(
        f"/api/v1/ai-studio/datasets/{ds_id}/yolo-zip",
        headers=headers,
        files={"file": ("readme.txt", b"not zip", "text/plain")},
    )
    assert response.status_code == 400


def test_sanitize_train_extras_whitelist():
    from worker.yolo_train_runner import sanitize_train_extras

    cfg = {
        "epochs": 10,
        "malicious": "rm -rf /",
        "workers": 4,
        "patience": 20,
        "device": "cuda:0",
    }
    out = sanitize_train_extras(cfg)
    assert out["workers"] == 4
    assert out["patience"] == 20
    assert "device" not in out
    assert "malicious" not in out
    assert "epochs" not in out
