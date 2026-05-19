"""Phase 4.7 — face recognition embedding drift detection.

Compares production face embeddings (sampled from recent events) against the
enrolled embedding stored on ``users.face_embedding``. When the mean cosine
distance crosses ``threshold`` we surface a drift alert in
``model_drift_alerts`` so the SOC team can re-enroll the user or investigate
the camera (lighting, angle, lens change, etc.).
"""

from __future__ import annotations

import logging
import math
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User

logger = logging.getLogger(__name__)


def _cosine_distance(a: list[float], b: list[float]) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        dot += float(x) * float(y)
        na += float(x) * float(x)
        nb += float(y) * float(y)
    denom = math.sqrt(na) * math.sqrt(nb)
    if denom <= 0:
        return None
    return 1.0 - (dot / denom)


async def detect_face_drift(
    db: AsyncSession,
    *,
    user_id: UUID,
    recent_embeddings: list[list[float]],
    threshold: float = 0.45,
) -> dict[str, Any]:
    """Return drift metrics for ``user_id`` given recent sampled embeddings.

    Output schema::

        {
          "user_id": str,
          "sample_count": int,
          "mean_distance": float | None,
          "max_distance": float | None,
          "drift_detected": bool,
          "threshold": float
        }
    """
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None or not getattr(user, "face_embedding", None):
        return {
            "user_id": str(user_id),
            "sample_count": 0,
            "mean_distance": None,
            "max_distance": None,
            "drift_detected": False,
            "threshold": threshold,
        }

    baseline = list(user.face_embedding)
    distances: list[float] = []
    for emb in recent_embeddings:
        d = _cosine_distance(baseline, list(emb))
        if d is not None:
            distances.append(d)

    if not distances:
        return {
            "user_id": str(user_id),
            "sample_count": 0,
            "mean_distance": None,
            "max_distance": None,
            "drift_detected": False,
            "threshold": threshold,
        }

    mean_d = sum(distances) / len(distances)
    max_d = max(distances)
    return {
        "user_id": str(user_id),
        "sample_count": len(distances),
        "mean_distance": mean_d,
        "max_distance": max_d,
        "drift_detected": mean_d >= threshold,
        "threshold": threshold,
    }
