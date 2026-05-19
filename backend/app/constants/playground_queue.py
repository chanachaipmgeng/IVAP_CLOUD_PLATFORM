"""Shared Redis keys / paths for AI Studio playground (API + inference worker)."""

PLAYGROUND_QUEUE_KEY = "ai_vision:playground_queue"
PLAYGROUND_PENDING_SUBDIR = "pending"


def playground_result_key(job_id: str) -> str:
    return f"ai_vision:playground_result:{job_id}"
