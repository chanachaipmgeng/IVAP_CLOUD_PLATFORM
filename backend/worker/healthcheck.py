"""สำหรับ Docker ``HEALTHCHECK`` / Compose ``healthcheck``.

* ทุก worker: ``REDIS_URL`` ping
* Inference worker เท่านั้น: ถ้า ``WORKER_HEALTHCHECK_STRICT=1`` ต้องมีคีย์
  ``ai_vision:worker_heartbeat:*`` ที่ ``timestamp`` ไม่เก่ากว่า ~50 วินาที
"""

from __future__ import annotations

import json
import os
import sys
import time

import redis


def _redis() -> redis.Redis:
    url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
    return redis.Redis.from_url(url, decode_responses=True)


def main() -> None:
    r = _redis()
    r.ping()

    if os.environ.get("WORKER_HEALTHCHECK_STRICT") != "1":
        return

    now = time.time()
    for key in r.scan_iter(match="ai_vision:worker_heartbeat:*"):
        raw = r.get(key)
        if not raw:
            continue
        try:
            d = json.loads(raw)
            ts = float(d.get("timestamp") or 0)
        except (json.JSONDecodeError, TypeError, ValueError):
            continue
        if now - ts < 50:
            return

    raise RuntimeError("no fresh worker heartbeat in Redis")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
