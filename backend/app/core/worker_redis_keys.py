"""คีย์ Redis ที่ใช้ร่วมกันระหว่าง API กับ inference worker (pub/sub reload โมเดล ฯลฯ)."""

WORKER_CONTROL_CHANNEL = "ai_vision:worker_control"
WORKER_RELOAD_RESULT_KEY_PREFIX = "ai_vision:worker_reload_result:"


def worker_reload_result_key(worker_id: str) -> str:
    return f"{WORKER_RELOAD_RESULT_KEY_PREFIX}{worker_id}"
