import io
import zipfile
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_studio import Dataset, TrainingJob
from app.models.tenant import Company
from app.models.user import User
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
    response = await client.get("/api/v1/ai-studio/datasets", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    row = next(d for d in data if d["id"] == str(ds.id))
    assert row["training_jobs_count"] == 1
    assert row["completed_training_jobs_count"] == 1
    assert "updated_at" in row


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
    response = await client.delete(
        f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers
    )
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
    response = await client.delete(
        f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers
    )
    assert response.status_code == 204

    list_jobs = await client.get("/api/v1/ai-studio/train", headers=headers)
    assert list_jobs.status_code == 200
    row = next(j for j in list_jobs.json() if j["id"] == str(job.id))
    assert row["dataset_id"] is None
    assert row["dataset_name"] == "Test Dataset"
    assert row["dataset_removed"] is True


@pytest.mark.asyncio
async def test_delete_training_job_completed(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    job_id = uuid4()
    job = TrainingJob(
        id=job_id,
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
    response = await client.delete(
        f"/api/v1/ai-studio/train/{job_id}",
        headers=headers,
        params={"delete_artifacts": "false"},
    )
    assert response.status_code == 204

    gone = await client.get(f"/api/v1/ai-studio/train/{job_id}", headers=headers)
    assert gone.status_code == 404


@pytest.mark.asyncio
async def test_delete_training_job_running_blocked(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    job_id = uuid4()
    job = TrainingJob(
        id=job_id,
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
    response = await client.delete(f"/api/v1/ai-studio/train/{job_id}", headers=headers)
    assert response.status_code == 400
    assert "completed or failed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_delete_training_job_removes_artifact_dirs(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
    tmp_path,
    monkeypatch,
):
    ds = await _create_dataset(db_session, test_company)
    job_id = uuid4()
    art_root = tmp_path / "artifacts" / str(job_id)
    art_root.mkdir(parents=True)
    (art_root / "results.csv").write_text("epoch,loss\n1,0.5\n", encoding="utf-8")
    run_root = tmp_path / "runs" / job_id.hex
    run_root.mkdir(parents=True)
    (run_root / "weights").mkdir()
    (run_root / "weights" / "last.pt").write_bytes(b"fake")

    monkeypatch.setattr(
        "app.services.training_run_artifacts_service.training_job_artifact_dir",
        lambda jid: str(tmp_path / "artifacts" / str(jid)),
    )
    monkeypatch.setattr(
        "app.services.ai_studio_service.training_job_run_dir",
        lambda jid: str(tmp_path / "runs" / jid.hex),
    )

    job = TrainingJob(
        id=job_id,
        company_id=test_company.id,
        dataset_id=ds.id,
        dataset_name_snapshot=ds.name,
        base_model="yolov8n.pt",
        status="failed",
        progress=0,
        error_message="Cancelled by user",
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.delete(
        f"/api/v1/ai-studio/train/{job_id}",
        headers=headers,
        params={"delete_artifacts": "true"},
    )
    assert response.status_code == 204
    assert not art_root.exists()
    assert not run_root.exists()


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
    response = await client.delete(
        f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers
    )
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
    response = await client.post("/api/v1/ai-studio/datasets", json={"name": "No Auth"})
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


@pytest.mark.asyncio
async def test_promote_training_job_creates_model_evaluation(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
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
        metrics={
            "metrics/precision(B)": 0.82,
            "metrics/recall(B)": 0.71,
            "metrics/mAP50(B)": 0.79,
            "metrics/mAP50-95(B)": 0.54,
            "__per_class__": {
                "Fire": {"AP50": 0.8, "precision": 0.81, "recall": 0.7},
                "Smoke": {"AP50": 0.75, "precision": 0.78, "recall": 0.65},
            },
            "__confusion_matrix__": [[10, 1], [2, 20]],
            "__class_names__": ["Fire", "Smoke"],
        },
    )
    from app.models.algorithm import AlgorithmDefinition

    db_session.add(
        AlgorithmDefinition(
            code="smoke_alarm",
            name="Smoke Alarm",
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
            "name": "Promoted Fire Smoke",
            "algorithm_code": "smoke_alarm",
            "model_type": "yolov8",
        },
    )
    assert response.status_code == 201
    model_id = response.json()["id"]
    assert response.json()["algorithm_code"] == "smoke_alarm"
    assert response.json()["config"]["metrics"]["metrics/mAP50(B)"] == 0.79
    assert response.json()["config"]["promoted_evaluation_id"]

    eval_id = response.json()["config"]["promoted_evaluation_id"]
    eval_resp = await client.get(
        f"/api/v1/ai-models/evaluations/{eval_id}",
        headers=headers,
    )
    assert eval_resp.status_code == 200
    body = eval_resp.json()
    assert body["status"] == "completed"
    assert body["training_job_id"] == str(job_id)
    assert body["dataset_id"] == str(ds.id)
    assert body["metrics"]["metrics/precision(B)"] == 0.82
    assert body["per_class"]["Fire"]["AP50"] == 0.8
    assert body["confusion_matrix"] == [[10, 1], [2, 20]]
    assert body["class_names"] == ["Fire", "Smoke"]

    evals = await client.get(
        f"/api/v1/ai-models/{model_id}/evaluations",
        headers=headers,
    )
    assert evals.status_code == 200
    assert evals.json()["total"] == 1


@pytest.mark.asyncio
async def test_promote_training_job_requires_algorithm_code(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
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
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-studio/train/{job_id}/promote",
        headers=headers,
        json={"name": "No Algo"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_promote_training_job_rejects_inactive_algorithm(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    from app.models.algorithm import AlgorithmDefinition

    ds = await _create_dataset(db_session, test_company)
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
    )
    db_session.add(
        AlgorithmDefinition(
            code="disabled_algo",
            name="Disabled",
            category="custom",
            description="",
            model_type="yolov8",
            is_active=False,
        )
    )
    db_session.add(job)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-studio/train/{job_id}/promote",
        headers=headers,
        json={"name": "Bad", "algorithm_code": "disabled_algo"},
    )
    assert response.status_code == 400


def test_split_training_job_metrics():
    from app.services.model_evaluation_service import split_training_job_metrics

    parts = split_training_job_metrics(
        {
            "metrics/mAP50(B)": 0.5,
            "__per_class__": {"a": {"AP50": 1.0}},
            "__confusion_matrix__": [[1, 0], [0, 1]],
            "__class_names__": ["a", "b"],
            "noise": {"x": 1},
        }
    )
    assert parts["metrics"] == {"metrics/mAP50(B)": 0.5}
    assert parts["per_class"] == {"a": {"AP50": 1.0}}
    assert parts["confusion_matrix"] == [[1, 0], [0, 1]]
    assert parts["class_names"] == ["a", "b"]


@pytest.mark.asyncio
async def test_playground_status_endpoint(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-studio/playground/status", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "playground_queue_length" in data
    assert "inference_workers_online" in data
    assert "active_playground_jobs" in data


@pytest.mark.asyncio
async def test_playground_model_preview_default(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get(
        "/api/v1/ai-studio/playground/model-preview",
        headers=headers,
        params={"algorithm_code": "yolov8"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["model_used"]["is_default"] is True
    assert (
        "YOLO" in body["model_used"]["name"]
        or "yolov" in body["model_used"]["name"].lower()
    )


async def _create_yolo_model(
    db_session: AsyncSession, company: Company, name: str, classes: list[str]
):
    from app.models.vision import AIModel

    model = AIModel(
        id=uuid4(),
        company_id=company.id,
        name=name,
        model_type="yolov8",
        file_path=f"/app/models_store/{name}.pt",
        version="1",
        config={"classes": classes},
        is_active=True,
    )
    db_session.add(model)
    await db_session.commit()
    await db_session.refresh(model)
    return model


@pytest.mark.asyncio
async def test_compare_models_returns_latest_completed_evaluation(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    from datetime import UTC, datetime, timedelta

    from app.models.model_evaluation import ModelEvaluation

    left = await _create_yolo_model(db_session, test_company, "LeftCam", ["box"])
    right = await _create_yolo_model(db_session, test_company, "RightCam", ["helmet"])
    now = datetime.now(UTC)
    db_session.add_all(
        [
            ModelEvaluation(
                id=uuid4(),
                company_id=test_company.id,
                ai_model_id=left.id,
                split="val",
                status="completed",
                metrics={"mAP50": 0.4, "precision": 0.5, "recall": 0.6},
                per_class={"box": {"AP50": 0.4}},
                class_names={"names": ["box"]},
                completed_at=now - timedelta(hours=2),
                created_at=now - timedelta(hours=2),
            ),
            ModelEvaluation(
                id=uuid4(),
                company_id=test_company.id,
                ai_model_id=left.id,
                split="val",
                status="completed",
                metrics={"mAP50": 0.91, "precision": 0.88, "recall": 0.8},
                per_class={"box": {"AP50": 0.91}},
                class_names={"names": ["box"]},
                completed_at=now,
                created_at=now,
            ),
            ModelEvaluation(
                id=uuid4(),
                company_id=test_company.id,
                ai_model_id=left.id,
                split="val",
                status="failed",
                metrics={"mAP50": 0.1},
                created_at=now + timedelta(minutes=1),
            ),
        ]
    )
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.get(
        "/api/v1/ai-studio/models/compare",
        headers=headers,
        params={"left_id": str(left.id), "right_id": str(right.id)},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["left"]["name"] == "LeftCam"
    assert body["left"]["class_list"] == ["box"]
    assert body["left"]["evaluation"]["metrics"]["mAP50"] == 0.91
    assert body["left"]["evaluation"]["class_names"] == ["box"]
    assert body["right"]["name"] == "RightCam"
    assert body["right"]["evaluation"] is None


@pytest.mark.asyncio
async def test_playground_image_accepts_camera_source_kind(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    seen: dict[str, str] = {}

    async def fake_infer(*_args, **kwargs):
        seen["source_kind"] = kwargs.get("source_kind")
        return {
            "detections": [],
            "annotated_image_url": None,
            "processing_time_ms": 1.0,
            "input_meta": {"source_kind": kwargs.get("source_kind")},
        }

    monkeypatch.setattr(
        "app.api.v1.endpoints.ai_studio.ai_studio_service.run_playground_inference_via_worker",
        fake_infer,
    )
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/ai-studio/playground/image",
        headers=headers,
        data={
            "algorithm_code": "yolov8",
            "confidence": "0.5",
            "source_kind": "camera",
        },
        files={"file": ("camera-frame.jpg", b"\xff\xd8\xff\xd9", "image/jpeg")},
    )
    assert response.status_code == 200
    assert seen["source_kind"] == "camera"
    assert response.json()["input_meta"]["source_kind"] == "camera"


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
