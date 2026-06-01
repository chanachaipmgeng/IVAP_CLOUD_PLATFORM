"""Tests for integration endpoint URL SSRF guard."""

from unittest.mock import patch

import pytest

from app.utils.integration_url_guard import (
    validate_integration_endpoint_url,
    validate_integration_endpoint_url_at_send,
    validate_integration_host_resolves,
)


def test_validate_allows_public_https():
    assert (
        validate_integration_endpoint_url("https://partner.example.com/hooks/ivap")
        == "https://partner.example.com/hooks/ivap"
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/hook",
        "http://localhost/hook",
        "https://10.0.0.5/hook",
        "ftp://example.com/hook",
        "https://metadata.google.internal/",
    ],
)
def test_validate_blocks_unsafe_urls(url: str):
    with pytest.raises(ValueError):
        validate_integration_endpoint_url(url)


def test_validate_host_resolves_blocks_private_dns():
    with patch(
        "app.utils.integration_url_guard.socket.getaddrinfo",
        return_value=[(2, 1, 6, "", ("10.0.0.8", 0))],
    ):
        with pytest.raises(ValueError):
            validate_integration_host_resolves("partner.example.com")


def test_validate_at_send_runs_dns_guard():
    with patch(
        "app.utils.integration_url_guard.socket.getaddrinfo",
        return_value=[(2, 1, 6, "", ("93.184.216.34", 0))],
    ):
        validate_integration_endpoint_url_at_send("https://partner.example.com/hook")

