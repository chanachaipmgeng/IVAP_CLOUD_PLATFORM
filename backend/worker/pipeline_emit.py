"""Event media flags + detection-event emit helpers for pipeline runners."""

from __future__ import annotations

from typing import Any


def _event_media_flags(ai_config: dict[str, Any]) -> tuple[bool, bool]:
    """(record_snapshot, record_clip) — default both True for legacy configs."""
    em = ai_config.get("event_media")
    if not em or not isinstance(em, dict):
        return True, True
    rs = em.get("record_snapshot", True)
    rc = em.get("record_clip", True)
    return (
        bool(rs) if isinstance(rs, bool) else True,
        bool(rc) if isinstance(rc, bool) else True,
    )
