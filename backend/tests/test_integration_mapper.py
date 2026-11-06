"""Tests for integration_mapper Phase 4 transforms."""

from types import SimpleNamespace

from app.services import integration_mapper


def test_sanitize_redact_paths_removes_nested_key():
    canonical = {
        "event": {"id": "1"},
        "payload": {"detections": [{"label": "face"}]},
    }
    out = integration_mapper.sanitize_canonical_payload(
        canonical,
        {"redact_paths": ["payload.detections"]},
    )
    assert "detections" not in out["payload"]


def test_computed_fields_merge_with_field_map():
    canonical = {"event": {"id": "evt-1", "type": "smoke_alarm"}}
    profile = {
        "field_map": {"eventId": "event.id"},
        "computed_fields": {
            "label": {
                "concat": [{"from": "event.type"}, {"const": ":"}, {"from": "event.id"}]
            }
        },
    }
    out = integration_mapper.apply_mapping_profile(canonical, profile)
    assert out["eventId"] == "evt-1"
    assert out["label"] == "smoke_alarm:evt-1"


def test_batch_array_v1_wraps_single_event():
    endpoint = SimpleNamespace(payload_mode="batch_array_v1", contract_version="2")
    wrapped = integration_mapper.wrap_outbound_for_mode({"eventId": "1"}, endpoint)
    assert wrapped["contract_version"] == "2"
    assert wrapped["event_count"] == 1
    assert wrapped["events"] == [{"eventId": "1"}]


def test_build_batch_envelope_multi_event():
    endpoint = SimpleNamespace(contract_version="1")
    body = integration_mapper.build_batch_envelope([{"a": 1}, {"b": 2}], endpoint)
    assert body["event_count"] == 2
    assert len(body["events"]) == 2
