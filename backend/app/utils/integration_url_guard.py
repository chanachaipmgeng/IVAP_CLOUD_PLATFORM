"""SSRF guardrails for outbound integration endpoint URLs."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.google",
    }
)


def _validate_ip_addr(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
    ):
        raise ValueError("Endpoint URL must not target private or reserved addresses")


def _validate_hostname_rules(host: str) -> None:
    normalized_host = (host or "").strip().lower().rstrip(".")
    if not normalized_host:
        raise ValueError("Endpoint URL must include a host")
    if normalized_host in _BLOCKED_HOSTNAMES:
        raise ValueError("Endpoint URL host is not allowed")
    if normalized_host.endswith(".localhost") or normalized_host.endswith(".local"):
        raise ValueError("Endpoint URL host is not allowed")


def validate_integration_host_resolves(host: str) -> None:
    """DNS rebinding guard — resolve hostname and reject private/reserved targets."""
    normalized_host = (host or "").strip().lower().rstrip(".")
    _validate_hostname_rules(normalized_host)
    try:
        ipaddress.ip_address(normalized_host)
        return
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(normalized_host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(
            f"Cannot resolve integration endpoint host: {normalized_host}"
        ) from exc
    if not infos:
        raise ValueError(f"Cannot resolve integration endpoint host: {normalized_host}")
    for info in infos:
        ip = info[4][0]
        _validate_ip_addr(ipaddress.ip_address(ip))


def validate_integration_endpoint_url_at_send(url: str) -> None:
    """Validate endpoint URL immediately before outbound HTTP (DNS rebinding)."""
    normalized = (url or "").strip()
    if not normalized:
        raise ValueError("Endpoint URL is required")
    parsed = urlparse(normalized)
    host = parsed.hostname
    if not host:
        raise ValueError("Endpoint URL must include a host")
    validate_integration_host_resolves(host)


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
    _validate_hostname_rules(host)

    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return normalized
    _validate_ip_addr(addr)
    return normalized
