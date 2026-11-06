"""
Consumes playground jobs from Redis: read pending image from shared volume,
run ML inference, write result JSON to Redis for the API to pick up.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os

import redis.asyncio as aioredis

from app.constants.playground_queue import PLAYGROUND_QUEUE_KEY, playground_result_key
from worker.playground_runner import run_playground_inference_sync
from worker.worker_activity import playground_job_enter, playground_job_exit

logger = logging.getLogger(__name__)

PLAYGROUND_DIR = os.environ.get("PLAYGROUND_DIR", "/app/playground")
RESULT_TTL_SEC = 600


async def process_playground_queue(redis_client: aioredis.Redis) -> None:
    logger.info("Playground inference worker listening on %s", PLAYGROUND_QUEUE_KEY)
    while True:
        try:
            popped = await redis_client.blpop(PLAYGROUND_QUEUE_KEY, timeout=2)
            if popped is None:
                continue
            _, raw_payload = popped
            payload_s = (
                raw_payload.decode() if isinstance(raw_payload, bytes) else raw_payload
            )
            try:
                task = json.loads(payload_s)
            except json.JSONDecodeError:
                logger.error("Invalid playground JSON: %s", payload_s[:200])
                continue

            job_id = task.get("job_id")
            if not job_id:
                logger.error("Missing job_id in playground task")
                continue

            pending_rel = task.get("pending_rel") or f"pending/{job_id}.bin"
            path = os.path.join(PLAYGROUND_DIR, pending_rel)
            rkey = playground_result_key(job_id)

            image_bytes = b""
            read_err: str | None = None
            try:
                with open(path, "rb") as f:
                    image_bytes = f.read()
            except OSError as exc:
                read_err = str(exc)
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass

            if read_err is not None:
                err_body = {
                    "detections": [],
                    "annotated_image_url": None,
                    "processing_time_ms": 0.0,
                    "demo_mode": False,
                    "demo_message": None,
                    "error": f"Could not read pending image: {read_err}",
                }
                await redis_client.set(
                    rkey, json.dumps(err_body).encode("utf-8"), ex=RESULT_TTL_SEC
                )
                continue

            playground_job_enter()
            try:
                try:
                    out = run_playground_inference_sync(
                        image_bytes,
                        str(task.get("algorithm_code", "yolov8")),
                        float(task.get("confidence", 0.5)),
                        task.get("model_path"),
                        company_id=task.get("company_id"),
                    )
                    await redis_client.set(
                        rkey, json.dumps(out).encode("utf-8"), ex=RESULT_TTL_SEC
                    )
                except Exception as exc:
                    logger.exception("Playground inference failed job_id=%s", job_id)
                    err_body = {
                        "detections": [],
                        "annotated_image_url": None,
                        "processing_time_ms": 0.0,
                        "demo_mode": False,
                        "demo_message": None,
                        "error": str(exc),
                    }
                    await redis_client.set(
                        rkey, json.dumps(err_body).encode("utf-8"), ex=RESULT_TTL_SEC
                    )
            finally:
                playground_job_exit()

        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Playground queue loop error")
            await asyncio.sleep(0.5)
