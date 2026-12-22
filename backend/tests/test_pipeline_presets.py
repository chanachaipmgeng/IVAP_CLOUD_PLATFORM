import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Company
from app.models.vision import AIModel, Camera
from app.services.pipeline_preset_service import resolve_tenant_model_for_catalog_key
from app.services.tenant_provision_service import provision_starter_models
from tests.conftest import get_auth_headers


def test_resolve_tenant_model_by_weight_basename(
    db_session: AsyncSession, test_company: Company
):
    """Legacy seed names (e.g. YOLOv8 Person Detector) still resolve via file_path."""
    yolo = AIModel(
        company_id=test_company.id,
        name="YOLOv8 Person Detector",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
        is_active=True,
    )
    ppe = AIModel(
        company_id=test_company.id,
        name="Custom PPE",
        model_type="yolov8",
        file_path="/app/models_store/ivap_th_ppe_core_v1.pt",
        algorithm_code="safety_helmet",
        is_active=True,
    )
    db_session.add_all([yolo, ppe])
    models = [yolo, ppe]
    assert resolve_tenant_model_for_catalog_key("yolov8n", models) is yolo
    assert resolve_tenant_model_for_catalog_key("th_ppe_core", models) is ppe


@pytest.mark.asyncio
async def test_list_presets(client: AsyncClient, superadmin_user):
    headers = get_auth_headers(superadmin_user)
    res = await client.get(
        "/api/v1/pipelines/presets",
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    by_code = {p["preset_code"]: p for p in data}
    assert "th_ppe_core" in by_code
    assert by_code["th_ppe_core"]["catalog_ready"] is True
    assert "people_counting" in by_code
    assert "smoking_identity" in by_code
    if "th_ppe_plus" in by_code:
        assert by_code["th_ppe_plus"]["catalog_ready"] is False


@pytest.mark.asyncio
async def test_create_from_plus_preset_rejected_until_catalog(
    client: AsyncClient,
    superadmin_user,
    db_session: AsyncSession,
    test_company: Company,
):
    headers = get_auth_headers(superadmin_user)
    await provision_starter_models(db_session, test_company.id)
    camera = Camera(
        company_id=test_company.id,
        name="Plus Cam",
        stream_url="rtsp://localhost/plus",
        protocol="rtsp",
        is_active=True,
    )
    db_session.add(camera)
    await db_session.commit()
    await db_session.refresh(camera)

    res = await client.post(
        f"/api/v1/pipelines/from-preset?company_id={test_company.id}",
        json={
            "preset_code": "th_ppe_plus",
            "camera_id": str(camera.id),
        },
        headers=headers,
    )
    assert res.status_code == 400
    assert "not ready" in (res.json().get("detail") or "").lower()


@pytest.mark.asyncio
async def test_create_pipeline_from_preset(
    client: AsyncClient,
    superadmin_user,
    db_session: AsyncSession,
    test_company: Company,
):
    headers = get_auth_headers(superadmin_user)

    await provision_starter_models(db_session, test_company.id)

    camera = Camera(
        company_id=test_company.id,
        name="Test Camera",
        stream_url="rtsp://localhost/test",
        protocol="rtsp",
        is_active=True,
    )
    db_session.add(camera)
    await db_session.commit()
    await db_session.refresh(camera)

    payload = {
        "preset_code": "th_ppe_core",
        "camera_id": str(camera.id),
        "name": "Factory Entrance PPE",
    }

    res = await client.post(
        f"/api/v1/pipelines/from-preset?company_id={test_company.id}",
        json=payload,
        headers=headers,
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["name"] == "Factory Entrance PPE"
    assert data["camera_id"] == str(camera.id)
    assert data["ai_config"]["cascade"]["enabled"] is True
    assert data["ai_config"]["event_label_mode"] == "include"
    assert data["ai_config"]["event_labels"] == ["head"]

    models_config = data["ai_config"]["cascade"]["models"]
    assert len(models_config) == 2
    roles = [m["role"] for m in models_config]
    assert "person_detection" in roles
    assert "attribute_detection" in roles

    worker_models = data["ai_config"]["models"]
    assert len(worker_models) == 2
    codes = [m["algorithm_code"] for m in worker_models]
    assert "person_detection" in codes
    assert "safety_helmet" in codes
    ppe_row = next(m for m in worker_models if m["algorithm_code"] == "safety_helmet")
    assert ppe_row.get("condition") == "run_only_if_person_detected"
    assert ppe_row.get("model_path")


_VEHICLES = ["car", "truck", "bus", "motorcycle"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("preset_code", "expected_models"),
    [
        ("factory_restricted_area", {"pedestrian_intrusion": ["person"]}),
        ("factory_vehicle_zone", {"vehicle_intrusion": _VEHICLES}),
        (
            "factory_person_vehicle",
            {
                "person_detection": ["person", *_VEHICLES],
                "human_vehicle_anticollision": None,
            },
        ),
        (
            "factory_still_worker",
            {"person_detection": ["person"], "prolonged_stillness": None},
        ),
        (
            "factory_loading_bay",
            {
                "person_detection": ["person", *_VEHICLES],
                "safety_helmet": None,
                "human_vehicle_anticollision": None,
            },
        ),
    ],
)
async def test_factory_presets_create_pipelines(
    client: AsyncClient,
    superadmin_user,
    db_session: AsyncSession,
    test_company: Company,
    preset_code: str,
    expected_models: dict,
):
    await provision_starter_models(db_session, test_company.id)
    camera = Camera(
        company_id=test_company.id,
        name="Factory Cam",
        stream_url="rtsp://localhost/factory",
        protocol="rtsp",
        is_active=True,
    )
    db_session.add(camera)
    await db_session.commit()
    await db_session.refresh(camera)

    res = await client.post(
        f"/api/v1/pipelines/from-preset?company_id={test_company.id}",
        json={"preset_code": preset_code, "camera_id": str(camera.id)},
        headers=get_auth_headers(superadmin_user),
    )
    assert res.status_code == 201, res.text
    models = res.json()["ai_config"]["models"]
    assert {
        m["algorithm_code"]: m.get("detection_labels") for m in models
    } == expected_models


def _det(label: str, code: str, bbox: list[float], **extra) -> dict:
    return {
        "label": label,
        "algorithm_code": code,
        "bbox": bbox,
        "confidence": 0.8,
        **extra,
    }


def _run_rules(preset_code: str, frames: list[list[dict]]) -> list[str]:
    """Event type per triggering frame, using the preset's rules and event filter."""
    import numpy as np

    from app.services.pipeline_preset_service import get_preset_by_code
    from worker.custom_logic import evaluate
    from worker.event_rules import resolve_pipeline_event_type
    from worker.utils import derive_non_face_event_type, detections_triggering_event

    config = get_preset_by_code(preset_code).ai_config
    states: dict[str, dict] = {}
    events = []
    for detections in frames:
        dets = list(detections)
        for rule in config.get("extra_models", []):
            code = rule["algorithm_code"]
            dets += evaluate(
                code,
                frame=np.zeros((480, 640, 3), dtype=np.uint8),
                previous_detections=list(dets),
                state=states.setdefault(code, {}),
                config=rule,
            )
        triggering = detections_triggering_event(dets, config)
        if triggering:
            events.append(
                resolve_pipeline_event_type(
                    dets, triggering, "yolov8", derive_non_face_event_type
                )
            )
    return events


def test_factory_zone_presets_trigger_on_their_own_labels():
    person = _det("person", "pedestrian_intrusion", [0, 0, 20, 40])
    truck = _det("truck", "vehicle_intrusion", [0, 0, 90, 60])
    assert _run_rules("factory_restricted_area", [[person]]) == ["pedestrian_intrusion"]
    assert _run_rules("factory_vehicle_zone", [[truck]]) == ["vehicle_intrusion"]


def test_factory_person_vehicle_presets_need_proximity():
    person = _det("person", "person_detection", [0, 0, 20, 40])
    near = _det("truck", "person_detection", [40, 0, 120, 60])
    far = _det("truck", "person_detection", [500, 300, 600, 400])
    for code in ("factory_person_vehicle", "factory_loading_bay"):
        assert _run_rules(code, [[person, far]]) == []
        assert _run_rules(code, [[person, near]]) == ["human_vehicle_anticollision"]

    helmet = _det("helmet", "safety_helmet", [0, 0, 10, 10])
    head = _det("head", "safety_helmet", [0, 0, 10, 10])
    assert _run_rules("factory_loading_bay", [[person, helmet]]) == []
    assert _run_rules("factory_loading_bay", [[person, head]]) == ["safety_helmet"]


def test_factory_still_worker_alerts_once_after_a_minute(monkeypatch):
    from worker.custom_logic import builtin

    clock = iter([0.0, 30.0, 61.0, 90.0])
    monkeypatch.setattr(builtin.time, "monotonic", lambda: next(clock))
    person = _det("person", "person_detection", [100, 100, 140, 200], track_id=1)
    assert _run_rules("factory_still_worker", [[person]] * 4) == ["prolonged_stillness"]
