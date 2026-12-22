from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from app.services import integration_service
from app.services.integration_facts import extract_event_facts
from app.services.integration_template_service import list_integration_templates


def test_facts_read_matched_face_person():
    facts = extract_event_facts(
        {
            "detections": [
                {
                    "label": "face:Ada",
                    "matched_user": "Ada",
                    "matched_user_id": "user-1",
                }
            ]
        }
    )
    assert facts["person_id"] == "user-1"
    assert facts["person_name"] == "Ada"
    assert facts["known"] is True
    assert facts["reason"] == "matched"


def test_facts_count_boxes_and_people_totals():
    facts = extract_event_facts(
        {
            "detections": [
                {"label": "box"},
                {"label": "box"},
                {
                    "label": "people_counting",
                    "algorithm_code": "people_counting",
                    "count_in": 2,
                    "count_out": 1,
                    "count_total": 3,
                },
            ]
        }
    )
    assert facts["box_count"] == 2
    assert facts["count_in"] == 2
    assert facts["count_out"] == 1
    assert facts["count_total"] == 3
    assert facts["labels"] == ["box", "people_counting"]


def test_facts_plate_prefers_text_then_label():
    with_text = extract_event_facts(
        {"detections": [{"label": "license_plate", "plate": "1กข 1234"}]}
    )
    assert with_text["plate"] == "1กข 1234"
    label_only = extract_event_facts({"detections": [{"label": "license_plate"}]})
    assert label_only["plate"] == "license_plate"


def test_blacklist_matches_unknown_or_listed_person():
    endpoint = SimpleNamespace(
        event_filter={
            "event_types": ["face_recognition"],
            "identity": "unknown",
            "person_ids": ["blocked-1"],
        }
    )
    unknown = extract_event_facts(
        {"detections": [{"label": "face", "matched_user": None}]}
    )
    listed = extract_event_facts(
        {
            "detections": [
                {
                    "label": "face:Blocked",
                    "matched_user": "Blocked",
                    "matched_user_id": "blocked-1",
                }
            ]
        }
    )
    other = extract_event_facts(
        {
            "detections": [
                {
                    "label": "face:Ada",
                    "matched_user": "Ada",
                    "matched_user_id": "user-1",
                }
            ]
        }
    )
    assert integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="info", facts=unknown
    )
    assert integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="info", facts=listed
    )
    assert not integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="info", facts=other
    )


def test_attendance_filter_requires_known_identity():
    endpoint = SimpleNamespace(
        event_filter={"event_types": ["face_recognition"], "identity": "known"}
    )
    known = {"known": True, "person_id": "user-1", "box_count": 0}
    unknown = {"known": False, "person_id": None, "box_count": 0}
    assert integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="info", facts=known
    )
    assert not integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="info", facts=unknown
    )


def test_legacy_filter_still_matches_without_facts_keys():
    endpoint = SimpleNamespace(event_filter={"event_types": ["face_recognition"]})
    assert integration_service.endpoint_matches_event(
        endpoint, event_type="face_recognition", severity="high"
    )


def _event(payload: dict, event_type: str = "face_recognition"):
    return SimpleNamespace(
        id=uuid4(),
        event_type=event_type,
        status="pending",
        severity="info",
        confidence=0.9,
        created_at=datetime.now(UTC),
        dedup_key="k",
        company_id=uuid4(),
        pipeline_id=uuid4(),
        camera_id=uuid4(),
        snapshot_url="/snapshots/a.jpg",
        clip_url=None,
        payload=payload,
    )


def test_each_template_maps_sample_payload():
    templates = {row["code"]: row for row in list_integration_templates()}
    assert set(templates) == {
        "attendance",
        "gate_open",
        "blacklist",
        "people_count",
        "box_count",
    }

    samples = {
        "attendance": _event(
            {
                "detections": [
                    {
                        "label": "face:Ada",
                        "matched_user": "Ada",
                        "matched_user_id": "user-1",
                    }
                ]
            }
        ),
        "blacklist": _event({"detections": [{"label": "face"}]}),
        "gate_open": _event(
            {"detections": [{"label": "license_plate", "text": "AB 1234"}]},
            event_type="plate_recognized",
        ),
        "people_count": _event(
            {
                "detections": [
                    {
                        "label": "people_counting",
                        "algorithm_code": "people_counting",
                        "count_in": 4,
                        "count_out": 1,
                        "count_total": 5,
                    }
                ]
            },
            event_type="count_updated",
        ),
        "box_count": _event(
            {"detections": [{"label": "box"}, {"label": "box"}]},
            event_type="yolov8_detection",
        ),
    }
    expected_keys = {
        "attendance": {
            "employee_id",
            "employee_name",
            "camera_id",
            "occurred_at",
            "snapshot_url",
        },
        "blacklist": {
            "employee_id",
            "employee_name",
            "reason",
            "camera_id",
            "occurred_at",
            "snapshot_url",
        },
        "gate_open": {"plate", "camera_id", "occurred_at", "snapshot_url"},
        "people_count": {
            "count_in",
            "count_out",
            "count_total",
            "camera_id",
            "occurred_at",
        },
        "box_count": {"box_count", "camera_id", "occurred_at", "snapshot_url"},
    }

    for code, event in samples.items():
        template = templates[code]
        endpoint = SimpleNamespace(
            payload_mode=template["payload_mode"],
            mapping_profile=template["mapping_profile"],
            contract_version="1",
        )
        canonical, outbound = integration_service.build_outbound_payload(
            event, endpoint
        )
        assert "facts" in canonical
        assert expected_keys[code] <= set(outbound)
        if code == "attendance":
            assert outbound["employee_id"] == "user-1"
            assert outbound["employee_name"] == "Ada"
        if code == "blacklist":
            assert outbound["reason"] == "unknown"
            assert outbound["employee_name"] == "Unknown"
        if code == "gate_open":
            assert outbound["plate"] == "AB 1234"
        if code == "people_count":
            assert outbound["count_total"] == 5
        if code == "box_count":
            assert outbound["box_count"] == 2


def test_canonical_endpoint_without_template_keeps_payload():
    event = _event({"detections": [{"label": "person"}]}, event_type="yolov8_detection")
    endpoint = SimpleNamespace(
        payload_mode="canonical_v1",
        mapping_profile=None,
        contract_version="1",
    )
    canonical, outbound = integration_service.build_outbound_payload(event, endpoint)
    assert outbound["payload"]["detections"][0]["label"] == "person"
    assert outbound["event"]["type"] == "yolov8_detection"
    assert canonical["facts"]["labels"] == ["person"]
    assert canonical["facts"]["box_count"] == 0
