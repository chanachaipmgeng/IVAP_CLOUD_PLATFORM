"""Queue face enrollment images for the GPU worker (InsightFace runs there, not on API)."""

import io
import json
import logging
import os
import uuid
from uuid import UUID

from PIL import Image

from app.core.queue_keys import FACE_ENROLL_QUEUE_KEY

logger = logging.getLogger(__name__)


async def enqueue_face_enroll_job(
    redis,
    user_id: UUID,
    company_id: UUID,
    image_bytes: bytes,
) -> str:
    """Persist image under snapshots volume and push job JSON to Redis."""
    job_id = uuid.uuid4().hex
    base = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
    pending = os.path.join(base, "face_enroll_pending")
    os.makedirs(pending, exist_ok=True)
    image_path = os.path.join(pending, f"{job_id}.jpg")

    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.convert("RGB").save(image_path, "JPEG", quality=92)
    except Exception as e:
        logger.warning("Invalid enroll image: %s", e)
        raise ValueError("Invalid or corrupt image file") from e

    payload = json.dumps(
        {
            "job_id": job_id,
            "user_id": str(user_id),
            "company_id": str(company_id),
            "image_path": image_path,
        }
    )
    await redis.rpush(FACE_ENROLL_QUEUE_KEY, payload.encode("utf-8"))
    logger.info("Face enroll job %s queued for user %s", job_id, user_id)
    return job_id
