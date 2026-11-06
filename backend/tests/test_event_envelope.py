"""Event-envelope schema validation (Phase G3, light step)."""

from app.schemas.event_envelope import validate_event_envelope


def test_valid_minimal_envelope():
    ok, err = validate_event_envelope({"pipeline_id": "p1", "company_id": "c1"})
    assert ok is True and err is None


def test_valid_full_envelope():
    ok, err = validate_event_envelope(
        {
            "pipeline_id": "p1",
            "company_id": "c1",
            "event_type": "detection",
            "camera_id": "cam1",
            "confidence": 0.87,
            "snapshot_url": "/snapshots/x.jpg",
            "severity": "high",
            "payload": {"boxes": []},
        }
    )
    assert ok is True and err is None


def test_missing_required_fields_rejected():
    assert validate_event_envelope({"company_id": "c1"})[0] is False
    assert validate_event_envelope({"pipeline_id": "p1"})[0] is False
    assert validate_event_envelope({"pipeline_id": "p1", "company_id": ""})[0] is False


def test_non_object_rejected():
    assert validate_event_envelope("not-a-dict")[0] is False
    assert validate_event_envelope(None)[0] is False
    assert validate_event_envelope([1, 2])[0] is False


def test_wrong_optional_types_rejected():
    assert (
        validate_event_envelope(
            {"pipeline_id": "p1", "company_id": "c1", "confidence": "high"}
        )[0]
        is False
    )
    assert (
        validate_event_envelope(
            {"pipeline_id": "p1", "company_id": "c1", "snapshot_url": 123}
        )[0]
        is False
    )


def test_payload_accepts_dict_or_list():
    assert (
        validate_event_envelope(
            {"pipeline_id": "p1", "company_id": "c1", "payload": {"a": 1}}
        )[0]
        is True
    )
    assert (
        validate_event_envelope(
            {"pipeline_id": "p1", "company_id": "c1", "payload": [1, 2]}
        )[0]
        is True
    )
