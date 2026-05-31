"""Merge stored stream credentials into RTSP/HTTP URLs without embedded auth."""

from __future__ import annotations

from urllib.parse import quote, urlparse, urlunparse


def url_has_embedded_credentials(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.username is not None


def apply_stream_credentials_to_url(
    url: str,
    *,
    username: str | None = None,
    password: str | None = None,
) -> str:
    """Return ``url`` with ``username`` / ``password`` injected when absent."""
    raw = (url or "").strip()
    if not raw or url_has_embedded_credentials(raw):
        return raw

    user = (username or "").strip()
    pwd = password or ""
    if not user and not pwd:
        return raw

    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("rtsp", "rtsps", "rtmp", "http", "https"):
        return raw

    host = parsed.hostname or ""
    if not host:
        return raw

    port_suffix = f":{parsed.port}" if parsed.port else ""
    auth_user = quote(user, safe="")
    if pwd:
        netloc = f"{auth_user}:{quote(pwd, safe='')}@{host}{port_suffix}"
    else:
        netloc = f"{auth_user}@{host}{port_suffix}"

    return urlunparse(
        (
            parsed.scheme,
            netloc,
            parsed.path,
            parsed.params,
            parsed.query,
            parsed.fragment,
        )
    )
