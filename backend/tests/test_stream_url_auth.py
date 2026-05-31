"""Tests for stream URL credential injection."""

from app.utils.stream_url_auth import (
    apply_stream_credentials_to_url,
    url_has_embedded_credentials,
)


def test_url_has_embedded_credentials():
    assert url_has_embedded_credentials("rtsp://user:pass@host/stream")
    assert not url_has_embedded_credentials("rtsp://host/stream")


def test_apply_credentials_rtsp():
    url = apply_stream_credentials_to_url(
        "rtsp://192.168.1.1:554/live",
        username="admin",
        password="s3cret!",
    )
    assert url == "rtsp://admin:s3cret%21@192.168.1.1:554/live"


def test_apply_credentials_skips_when_url_has_auth():
    original = "rtsp://inline:pass@host/stream"
    assert (
        apply_stream_credentials_to_url(original, username="db", password="x")
        == original
    )


def test_apply_credentials_noop_without_creds():
    url = "rtsp://host/stream"
    assert apply_stream_credentials_to_url(url) == url
