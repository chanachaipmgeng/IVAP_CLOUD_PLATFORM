"""Shared Redis keys / paths for AI Studio playground (API + inference worker)."""

PLAYGROUND_QUEUE_KEY = "ai_vision:playground_queue"
PLAYGROUND_PENDING_SUBDIR = "pending"
PLAYGROUND_HISTORY_KEY_PREFIX = "ai_vision:playground_history:"
PLAYGROUND_HISTORY_MAX = 25
PLAYGROUND_HISTORY_TTL_SEC = 7 * 24 * 3600


def playground_result_key(job_id: str) -> str:
    return f"ai_vision:playground_result:{job_id}"


def playground_history_key(company_id: str) -> str:
    return f"{PLAYGROUND_HISTORY_KEY_PREFIX}{company_id}"
