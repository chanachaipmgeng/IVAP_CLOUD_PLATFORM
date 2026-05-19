"""Browser camera ingest: ``stream_url`` uses ``browser://{uuid}`` for Redis queue + meta keys."""

from __future__ import annotations

import re
from uuid import UUID

BROWSER_STREAM_PREFIX = "browser://"
_FEED_ID_RE = re.compile(
    rf"^{re.escape(BROWSER_STREAM_PREFIX)}(?P<fid>[0-9a-f]{{8}}-?[0-9a-f]{{4}}-?[0-9a-f]{{4}}-?[0-9a-f]{{4}}-?[0-9a-f]{{12}})$",
    re.IGNORECASE,
)


def format_browser_stream_url(feed_id: UUID) -> str:
    return f"{BROWSER_STREAM_PREFIX}{feed_id}"


def parse_browser_feed_id(stream_url: str) -> str | None:
    """Return feed id string (lowercase UUID) if ``stream_url`` is ``browser://...``, else None."""
    if not stream_url or not isinstance(stream_url, str):
        return None
    m = _FEED_ID_RE.match(stream_url.strip())
    if not m:
        return None
    try:
        return str(UUID(m.group("fid")))
    except ValueError:
        return None


def is_browser_protocol(protocol: str | None) -> bool:
    return (protocol or "").lower() == "browser"
