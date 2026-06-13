"""Webhook HMAC signing (Phase D4)."""

import hashlib
import hmac
from types import SimpleNamespace

from app.services.integration_transports import _signature_headers


def test_no_secret_no_signature():
    endpoint = SimpleNamespace(auth_config=None)
    assert _signature_headers(endpoint, b"{}") == {}
    endpoint2 = SimpleNamespace(auth_config={"other": "x"})
    assert _signature_headers(endpoint2, b"{}") == {}


def test_signature_is_valid_hmac_over_timestamp_and_body():
    secret = "s3cr3t-signing-key"
    body = b'{"event":"detection","id":42}'
    endpoint = SimpleNamespace(auth_config={"signing_secret": secret})

    headers = _signature_headers(endpoint, body)
    assert "X-IVAP-Timestamp" in headers
    assert headers["X-IVAP-Signature"].startswith("sha256=")

    ts = headers["X-IVAP-Timestamp"]
    expected = hmac.new(
        secret.encode(), ts.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    assert headers["X-IVAP-Signature"] == f"sha256={expected}"
