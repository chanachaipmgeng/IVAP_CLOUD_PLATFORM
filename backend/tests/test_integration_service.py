from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import integration_service
from app.utils.credential_crypto import encrypt_credentials


def _fake_event():
    return SimpleNamespace(
        id=uuid4(),
        event_type="face_recognition",
        status="pending",
        severity="high",
        confidence=0.93,
        created_at=datetime.now(timezone.utc),
        dedup_key="abc-123",
        company_id=uuid4(),
        pipeline_id=uuid4(),
        camera_id=uuid4(),
        snapshot_url="/snapshots/a.jpg",
        clip_url="/clips/a.mp4",
        payload={"detections": [{"label": "face:John"}]},
    )


def test_build_canonical_payload_resolves_media_urls(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://api.example.com")
    event = _fake_event()
    payload = integration_service.build_canonical_payload(event)
    assert payload["media"]["snapshot_url"] == "https://api.example.com/snapshots/a.jpg"
    assert payload["media"]["clip_url"] == "https://api.example.com/clips/a.mp4"


def test_build_idempotency_key_includes_endpoint():
    event = _fake_event()
    endpoint_id = uuid4()
    key = integration_service.build_idempotency_key(event, endpoint_id)
    assert key == f"abc-123:{endpoint_id}"


def test_build_outbound_payload_maps_snapshot_and_clip():
    event = _fake_event()
    endpoint = SimpleNamespace(
        payload_mode="mapped_v1",
        mapping_profile={
            "field_map": {
                "imageUrl": "media.snapshot_url",
                "videoUrl": "media.clip_url",
            }
        },
    )
    _canonical, outbound = integration_service.build_outbound_payload(event, endpoint)
    assert outbound["imageUrl"] == "http://localhost:8000/snapshots/a.jpg"
    assert outbound["videoUrl"] == "http://localhost:8000/clips/a.mp4"


def test_apply_mapping_profile_field_map_and_const():
    canonical = {
        "event": {"id": "evt-1", "type": "face_recognition"},
        "context": {"camera_id": "cam-1"},
    }
    mapping = {
        "field_map": {
            "payload.eventId": "event.id",
            "payload.camera.id": "context.camera_id",
            "payload.kind": {"const": "alarm"},
        }
    }
    out = integration_service.apply_mapping_profile(canonical, mapping)
    assert out["payload"]["eventId"] == "evt-1"
    assert out["payload"]["camera"]["id"] == "cam-1"
    assert out["payload"]["kind"] == "alarm"


def test_build_outbound_payload_mapped_v1_uses_mapping_profile():
    event = _fake_event()
    endpoint = SimpleNamespace(
        payload_mode="mapped_v1",
        mapping_profile={
            "field_map": {
                "event_id": "event.id",
                "event_type": "event.type",
            }
        },
    )
    canonical, outbound = integration_service.build_outbound_payload(event, endpoint)
    assert canonical["event"]["type"] == "face_recognition"
    assert outbound["event_id"] == str(event.id)
    assert outbound["event_type"] == "face_recognition"


def test_apply_mapping_profile_supports_first_of_concat_and_now():
    canonical = {
        "event": {"id": "evt-1", "type": "yolov8_detection"},
        "context": {"camera_id": None, "pipeline_id": "pipe-1"},
    }
    mapping = {
        "field_map": {
            "meta.entity_id": {
                "first_of": ["context.camera_id", "context.pipeline_id"],
                "default": "n/a",
            },
            "meta.label": {
                "concat": [{"from": "event.type"}, {"const": ":"}, {"from": "event.id"}]
            },
            "meta.generated_at": {"op": "now_iso"},
        }
    }
    out = integration_service.apply_mapping_profile(canonical, mapping)
    assert out["meta"]["entity_id"] == "pipe-1"
    assert out["meta"]["label"] == "yolov8_detection:evt-1"
    assert "T" in out["meta"]["generated_at"]


def test_build_auth_headers_reads_encrypted_auth_blob():
    endpoint = SimpleNamespace(
        auth_type="bearer",
        auth_blob=encrypt_credentials({"token": "secret-token"}),
        auth_config={"token_configured": True},
    )
    headers = integration_service.build_auth_headers(endpoint, b'{"x":1}')
    assert headers["Authorization"] == "Bearer secret-token"


def test_endpoint_matches_event_respects_pipeline_ids_filter():
    pipeline_id = uuid4()
    endpoint = SimpleNamespace(
        event_filter={"pipeline_ids": [str(pipeline_id)]},
    )
    assert integration_service.endpoint_matches_event(
        endpoint,
        event_type="face_recognition",
        severity="high",
        pipeline_id=pipeline_id,
    )
    assert not integration_service.endpoint_matches_event(
        endpoint,
        event_type="face_recognition",
        severity="high",
        pipeline_id=uuid4(),
    )


def test_endpoint_matches_event_respects_severities_filter():
    endpoint = SimpleNamespace(
        event_filter={"severities": ["high"]},
    )
    assert integration_service.endpoint_matches_event(
        endpoint,
        event_type="yolov8_detection",
        severity="high",
    )
    assert not integration_service.endpoint_matches_event(
        endpoint,
        event_type="yolov8_detection",
        severity="info",
    )


@pytest.mark.asyncio
async def test_schedule_deliveries_skips_when_flag_disabled(monkeypatch):
    monkeypatch.setenv("ENABLE_DATA_INTEGRATION", "0")
    event = SimpleNamespace(company_id=uuid4(), event_type="test", pipeline_id=None)

    class _StubDb:
        pass

    rows = await integration_service.schedule_deliveries_for_event(_StubDb(), event=event)
    assert rows == []


@pytest.mark.asyncio
async def test_retry_delivery_resets_state():
    delivery = SimpleNamespace(
        status="dead_letter",
        next_retry_at=datetime.now(timezone.utc),
        error_detail="timeout",
        response_body_snippet="failed",
        response_status=500,
        latency_ms=123.0,
        sent_at=datetime.now(timezone.utc),
        attempt_count=8,
    )

    class _DB:
        async def flush(self):
            return None

    row = await integration_service.retry_delivery(_DB(), delivery)
    assert row.status == "pending"
    assert row.next_retry_at is None
    assert row.error_detail is None
    assert row.response_body_snippet is None
    assert row.response_status is None
    assert row.latency_ms is None
    assert row.sent_at is None
    assert row.attempt_count == 0
