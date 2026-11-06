"""Schedule window helper for pipeline AI gating."""

from __future__ import annotations

from datetime import datetime


def is_within_schedule(schedule_config: dict | None) -> bool:
    """
    Check if the current server time is within the allowed AI schedule.
    Schedule object: { enabled: bool, days: list[str], time_start: str, time_end: str }
    """
    if not schedule_config or not schedule_config.get("enabled"):
        return True

    days = schedule_config.get("days", [])
    if not days:
        return True

    now = datetime.now()
    current_day = now.strftime("%a")  # "Mon", "Tue", ...
    if current_day not in days:
        return False

    t_start = schedule_config.get("time_start", "00:00")
    t_end = schedule_config.get("time_end", "23:59")

    current_time_str = now.strftime("%H:%M")
    return t_start <= current_time_str <= t_end
