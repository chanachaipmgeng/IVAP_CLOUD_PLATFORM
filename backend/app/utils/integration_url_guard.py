"""SSRF guardrails for outbound integration endpoint URLs."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.google",
    }
)


def validate_integration_endpoint_url(url: str) -> str:
    """Return normalized URL or raise ``ValueError`` when host/scheme is not allowed."""
    normalized = (url or "").strip()
    if not normalized:
        raise ValueError("Endpoint URL is required")

    parsed = urlparse(normalized)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise ValueError("Endpoint URL must use http or https")

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("Endpoint URL must include a host")

    if host in _BLOCKED_HOSTNAMES:
        raise ValueError("Endpoint URL host is not allowed")

    if host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Endpoint URL host is not allowed")

    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return normalized

    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
    ):
        raise ValueError("Endpoint URL must not target private or reserved addresses")

    return normalized
