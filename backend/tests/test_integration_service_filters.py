"""Integration service filter/auth/normalize helpers beyond existing coverage."""

from __future__ import annotations

import base64
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import integration_service as integ
from app.utils.credential_crypto import encrypt_credentials


def test_normalize_helpers():
    assert integ._normalize_rate_limit_rps(None) is None
    assert integ._normalize_rate_limit_rps(0) == 1
    assert integ._normalize_rate_limit_rps(5000) == 1000
    assert integ._normalize_batch_settings(
        batch_enabled=True, batch_max_events=999, batch_flush_seconds=999
    ) == (True, 100, 300)
    assert integ._normalize_auth_type(" Bearer ") == "bearer"
    with pytest.raises(ValueError):
        integ._normalize_auth_type("oauth")


def test_public_auth_config_and_blob():
    assert integ._public_auth_config("none", {}) is None
    assert integ._public_auth_config("bearer", {"token": "abc"}) == {
        "token_configured": True
    }
    assert integ._public_auth_config("basic", {"username": "u", "password": "p"}) == {
        "username": "u",
        "password_configured": True,
    }
    assert integ._public_auth_config("hmac", {"secret": "s"}) == {
        "secret_configured": True
    }
    assert integ._encrypted_auth_blob("none", {"token": "x"}) is None
    blob = integ._encrypted_auth_blob("bearer", {"token": "secret-token"})
    assert isinstance(blob, str) and blob


def test_endpoint_matches_event_filters():
    pipe = uuid4()
    ep = SimpleNamespace(
        event_filter={
            "pipeline_ids": [str(pipe)],
            "event_types": ["PPE_MISSING"],
            "severities": ["high"],
        }
    )
    assert (
        integ.endpoint_matches_event(
            ep, event_type="ppe_missing", severity="HIGH", pipeline_id=pipe
        )
        is True
    )
    assert (
        integ.endpoint_matches_event(
            ep, event_type="face", severity="high", pipeline_id=pipe
        )
        is False
    )
    assert (
        integ.endpoint_matches_event(
            ep, event_type="ppe_missing", severity="low", pipeline_id=pipe
        )
        is False
    )
    assert (
        integ.endpoint_matches_event(
            ep, event_type="ppe_missing", severity="high", pipeline_id=uuid4()
        )
        is False
    )
    # severity None treated as info — filtered out when only high allowed
    assert (
        integ.endpoint_matches_event(
            ep, event_type="ppe_missing", severity=None, pipeline_id=pipe
        )
        is False
    )
    empty = SimpleNamespace(event_filter={})
    assert integ.endpoint_matches_event(empty, event_type="x", severity=None) is True
    bad = SimpleNamespace(event_filter="not-a-dict")
    assert integ.endpoint_matches_event(bad, event_type="x", severity="info") is True


def test_build_auth_headers_bearer_basic_hmac(monkeypatch):
    body = b'{"a":1}'
    bearer = SimpleNamespace(
        auth_type="bearer",
        auth_blob=None,
        auth_config={"token": "tok"},
    )
    assert integ.build_auth_headers(bearer, body)["Authorization"] == "Bearer tok"

    basic = SimpleNamespace(
        auth_type="basic",
        auth_blob=None,
        auth_config={"username": "u", "password": "p"},
    )
    expected = base64.b64encode(b"u:p").decode("ascii")
    assert integ.build_auth_headers(basic, body)["Authorization"] == f"Basic {expected}"

    monkeypatch.setattr(integ.time, "time", lambda: 1_700_000_000)
    monkeypatch.setattr(integ.secrets, "token_hex", lambda n: "aabbccdd" * (n // 4 + 1))
    hmac_ep = SimpleNamespace(
        auth_type="hmac",
        auth_blob=encrypt_credentials({"secret": "sekrit"}),
        auth_config=None,
    )
    headers = integ.build_auth_headers(hmac_ep, body)
    assert "X-IVAP-Timestamp" in headers
    assert "X-IVAP-Nonce" in headers
    assert "X-IVAP-Signature" in headers


def test_effective_auth_config_blob_and_fallback():
    blob = encrypt_credentials({"token": "from-blob"})
    ep = SimpleNamespace(auth_blob=blob, auth_config={"token": "plain"})
    assert integ._effective_auth_config(ep)["token"] == "from-blob"

    ep_bad = SimpleNamespace(auth_blob="not-valid", auth_config={"token": "plain"})
    # decrypt failure → empty dict (exception path)
    assert integ._effective_auth_config(ep_bad) == {}

    ep_plain = SimpleNamespace(auth_blob=None, auth_config={"token": "plain"})
    assert integ._effective_auth_config(ep_plain)["token"] == "plain"


def test_mark_delivery_success_and_failure():
    d = SimpleNamespace(
        status="pending",
        latency_ms=None,
        response_status=None,
        payload_preview=None,
        error_detail="old",
        response_body_snippet="old",
        sent_at=None,
    )
    integ.mark_delivery_success(
        d, latency_ms=12.5, response_status=200, payload_preview={"ok": True}
    )
    assert d.status == "success"
    assert d.error_detail is None
    assert d.sent_at is not None

    integ.mark_delivery_failure(
        d,
        response_status=500,
        response_body_snippet="err",
        error_detail="boom",
        latency_ms=3.0,
    )
    assert d.status == "failed"
    assert d.error_detail == "boom"
