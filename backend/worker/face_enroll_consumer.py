"""Consume face enrollment jobs from Redis; extract embedding on worker; update PostgreSQL."""

import asyncio
import json
import logging
import os

import cv2
import redis.asyncio as aioredis

from app.core.queue_keys import FACE_ENROLL_QUEUE_KEY
from worker.config import get_worker_settings
from worker.face_matcher import _get_pool
from worker.model_cache import acquire_face
from worker.worker_activity import face_enroll_job_enter, face_enroll_job_exit

logger = logging.getLogger(__name__)


def _safe_unlink(path: str) -> None:
    try:
        if path and os.path.isfile(path):
            os.unlink(path)
    except OSError:
        pass


def process_face_enroll_sync(task: dict, database_url: str, device: str) -> None:
    path = task.get("image_path")
    user_id = task.get("user_id")
    company_id = task.get("company_id")
    job_id = task.get("job_id", "")
    if not path or not user_id or not company_id:
        logger.error("Invalid face enroll task payload: %s", task)
        return

    emb = None
    try:
        frame = cv2.imread(path)
        if frame is None:
            logger.error("Could not read enroll image: %s", path)
            _safe_unlink(path)
            return

        # Prefer shared ai-core face embed when configured
        # (AI_CORE_FACE_URL or AI_CORE_MGMT_URL + key).
        from ivap_vision.ai_core_urls import (
            ai_core_api_key,
            resolve_ai_core_process_url,
        )

        ws = get_worker_settings()
        face_url = resolve_ai_core_process_url("face")
        face_key = ai_core_api_key()
        if face_url and face_key:
            try:
                import httpx

                ok, buf = cv2.imencode(".jpg", frame)
                if ok:
                    timeout = float(
                        getattr(ws, "AI_CORE_FACE_TIMEOUT_SECONDS", 30.0) or 30.0
                    )
                    with httpx.Client(
                        base_url=face_url.rstrip("/"),
                        timeout=httpx.Timeout(timeout, connect=10.0),
                        headers={"X-API-Key": face_key},
                    ) as client:
                        resp = client.post(
                            "/v1/vision/face/embed",
                            data={"maxFaces": "1", "preCropped": "false"},
                            files={"file": ("enroll.jpg", buf.tobytes(), "image/jpeg")},
                        )
                        resp.raise_for_status()
                        faces = (resp.json() or {}).get("faces") or []
                        if faces and len(faces[0].get("embedding") or []) == 512:
                            import numpy as np

                            emb = np.asarray(faces[0]["embedding"], dtype=np.float32)
            except Exception:
                logger.warning(
                    "ai-core face embed failed for enroll job=%s",
                    job_id,
                    exc_info=True,
                )

        if emb is None:
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback

            if face_url and face_key and not ai_core_direct_fallback():
                logger.error(
                    "ai-core face embed produced no embedding for enroll job=%s", job_id
                )
                _safe_unlink(path)
                return
            fr, rel = acquire_face(device, None, (640, 640))
            try:
                emb = fr.get_embedding(frame)
            finally:
                rel()
    except Exception:
        logger.exception("Face enroll extraction failed job=%s", job_id)

    if emb is None:
        logger.warning("No embedding for enroll job=%s user=%s", job_id, user_id)
        _safe_unlink(path)
        return

    vec_str = "[" + ",".join(str(float(v)) for v in emb.tolist()) + "]"
    pool = _get_pool(database_url)
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET face_embedding = %s::vector
                WHERE id = %s::uuid AND company_id = %s::uuid
                """,
                (vec_str, user_id, company_id),
            )
            updated = cur.rowcount
        conn.commit()
        if updated:
            logger.info("Face enroll stored for user=%s job=%s", user_id, job_id)
        else:
            logger.warning(
                "Face enroll: no user row updated user=%s company=%s job=%s",
                user_id,
                company_id,
                job_id,
            )
    except Exception:
        logger.exception("Face enroll DB update failed job=%s", job_id)
        conn.rollback()
    finally:
        pool.putconn(conn)
        _safe_unlink(path)


async def process_face_enroll_tasks(redis_client: aioredis.Redis) -> None:
    settings = get_worker_settings()
    loop = asyncio.get_running_loop()
    logger.info("Face enroll consumer listening on %s", FACE_ENROLL_QUEUE_KEY)

    while True:
        try:
            result = await redis_client.blpop(FACE_ENROLL_QUEUE_KEY, timeout=5)
            if result is None:
                continue

            _, raw = result
            payload = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON on face enroll queue: %s", payload[:200])
                continue

            from ivap_vision.jobs import job_version_supported

            if not job_version_supported(task):
                logger.error(
                    "Unsupported face enroll version=%s payload=%s",
                    task.get("version"),
                    payload[:200],
                )
                continue

            face_enroll_job_enter()
            try:
                await loop.run_in_executor(
                    None,
                    process_face_enroll_sync,
                    task,
                    settings.DATABASE_URL,
                    settings.WORKER_DEVICE,
                )
            finally:
                face_enroll_job_exit()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Face enroll queue loop error")
            await asyncio.sleep(1)
