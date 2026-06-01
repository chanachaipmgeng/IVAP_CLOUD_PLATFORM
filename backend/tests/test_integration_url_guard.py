"""Tests for integration endpoint URL SSRF guard."""

import pytest

from app.utils.integration_url_guard import validate_integration_endpoint_url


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
