"""Resolve effective session / idle policy for the UI."""

from __future__ import annotations

import os

from app.core.config import get_settings
from app.models.setting import CompanySetting
from app.schemas.setting_schema import SessionPolicyResponse, SessionPolicyUpdate

IDLE_MIN = 5
IDLE_MAX = 480
WARNING_LEAD_MIN = 1
WARNING_LEAD_MAX = 60


def _env_truthy(name: str, default: str = "0") -> bool:
    raw = os.getenv(name, default)
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def refresh_token_enabled() -> bool:
    return _env_truthy("ENABLE_REFRESH_TOKEN", "1")


def _platform_idle_minutes() -> int:
    return max(IDLE_MIN, min(IDLE_MAX, get_settings().SESSION_IDLE_TIMEOUT_MINUTES))


def _platform_warning_lead() -> int:
    return max(
        WARNING_LEAD_MIN,
        min(WARNING_LEAD_MAX, get_settings().SESSION_IDLE_WARNING_LEAD_MINUTES),
    )


def effective_session_policy(settings: CompanySetting | None) -> SessionPolicyResponse:
    cfg = get_settings()
    policy = dict(settings.session_policy or {}) if settings else {}

    idle = policy.get("idle_timeout_minutes")
    if idle is not None:
        idle_minutes = max(IDLE_MIN, min(IDLE_MAX, int(idle)))
    else:
        idle_minutes = _platform_idle_minutes()

    lead = policy.get("idle_warning_lead_minutes")
    if lead is not None:
        lead_minutes = max(WARNING_LEAD_MIN, min(WARNING_LEAD_MAX, int(lead)))
    else:
        lead_minutes = _platform_warning_lead()

    if lead_minutes >= idle_minutes:
        lead_minutes = max(WARNING_LEAD_MIN, idle_minutes - 1)

    return SessionPolicyResponse(
        idle_timeout_minutes=idle_minutes,
        idle_warning_lead_minutes=lead_minutes,
        access_token_expire_minutes=max(1, cfg.ACCESS_TOKEN_EXPIRE_MINUTES),
        refresh_token_enabled=refresh_token_enabled(),
    )


def merge_session_policy_update(
    current: dict | None,
    data: SessionPolicyUpdate,
) -> dict:
    merged = dict(current or {})
    update = data.model_dump(exclude_unset=True)
    for key, value in update.items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value

    idle = merged.get("idle_timeout_minutes")
    lead = merged.get("idle_warning_lead_minutes")
    if idle is not None:
        merged["idle_timeout_minutes"] = max(IDLE_MIN, min(IDLE_MAX, int(idle)))
    if lead is not None:
        merged["idle_warning_lead_minutes"] = max(
            WARNING_LEAD_MIN, min(WARNING_LEAD_MAX, int(lead))
        )
    eff_idle = merged.get("idle_timeout_minutes", _platform_idle_minutes())
    eff_lead = merged.get("idle_warning_lead_minutes", _platform_warning_lead())
    if eff_lead >= eff_idle:
        merged["idle_warning_lead_minutes"] = max(WARNING_LEAD_MIN, eff_idle - 1)
    return merged
