from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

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
