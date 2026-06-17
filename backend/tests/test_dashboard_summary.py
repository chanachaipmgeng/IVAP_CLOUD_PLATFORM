from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.vision import AIModel, Camera, Pipeline
from app.services import dashboard_service


async def _seed_events(db: AsyncSession, company_id, statuses: list[str]):
    cam = Camera(
        id=uuid4(),
        company_id=company_id,
        location_id=None,
        name="Gate",
        stream_url="rtsp://192.168.0.1/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=company_id,
        name="Yolo",
        model_type="yolo",
        file_path="y.pt",
        version="1.0",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=company_id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 5},
        status="running",
        is_active=True,
    )
    db.add_all([cam, mdl, pipe])
    for st in statuses:
        db.add(
            Event(
                pipeline_id=pipe.id,
                camera_id=cam.id,
                company_id=company_id,
                event_type="line_cross",
                payload={"k": "v"},
                status=st,
            )
        )
    await db.commit()


@pytest.mark.asyncio
async def test_summary_payload_total_and_pending(
    db_session: AsyncSession, test_company
):
    await _seed_events(
        db_session,
        test_company.id,
        statuses=["pending", "pending", "handled", "dismissed"],
    )

    payload = await dashboard_service.get_summary_payload(
        db_session,
        test_company.id,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
    )

    # The folded conditional aggregate must still split total vs pending correctly.
    assert payload["total_events"] == 4
    assert payload["pending_events"] == 2
    assert payload["active_cameras"] == 1
    assert payload["running_pipelines"] == 1


@pytest.mark.asyncio
async def test_summary_payload_no_pending(db_session: AsyncSession, test_company):
    await _seed_events(db_session, test_company.id, statuses=["handled", "handled"])

    payload = await dashboard_service.get_summary_payload(
        db_session,
        test_company.id,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
    )

    assert payload["total_events"] == 2
    assert payload["pending_events"] == 0


@pytest.mark.asyncio
async def test_detections_by_label_payload_counts_labels(
    db_session: AsyncSession, test_company
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Gate",
        stream_url="rtsp://192.168.0.1/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="PPE",
        model_type="yolo",
        file_path="ppe.pt",
        version="1.0",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 5},
        status="running",
        is_active=True,
    )
    db_session.add_all([cam, mdl, pipe])
    db_session.add(
        Event(
            pipeline_id=pipe.id,
            camera_id=cam.id,
            company_id=test_company.id,
            event_type="safety_helmet",
            payload={
                "detections": [
                    {"label": "no_helmet", "confidence": 0.9},
                    {"label": "person", "confidence": 0.8},
                ],
            },
            status="pending",
        )
    )
    db_session.add(
        Event(
            pipeline_id=pipe.id,
            camera_id=cam.id,
            company_id=test_company.id,
            event_type="safety_helmet",
            payload={"detections": [{"label": "no_helmet", "confidence": 0.85}]},
            status="pending",
        )
    )
    await db_session.commit()

    rows = await dashboard_service.get_detections_by_label_payload(
        db_session,
        test_company.id,
        type_days=30,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
    )
    by_label = {r["label"]: r["count"] for r in rows}
    assert by_label.get("no_helmet") == 2
    assert by_label.get("person") == 1
