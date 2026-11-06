"""Background task: auto-curate hard negatives from event feedback (Phase 1.3).

ทุก ``FEEDBACK_CURATOR_INTERVAL_SECONDS`` (default 6 ชม.) ตรวจ ``event_feedback``
verdict=``false_positive`` ของ 7 วันล่าสุด แล้วคัดลอก snapshot ของ event
ไป dataset ``{tenant}-hard-negatives`` (สร้างใหม่ถ้ายังไม่มี) เป็นภาพ
**ไม่มี label** เพื่อเทรนรอบถัดไปเรียนรู้ว่าไม่ใช่วัตถุที่ต้องตรวจจับ.

เปิด/ปิดด้วย env ``ENABLE_FEEDBACK_CURATOR=1`` (default `1`).
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select

logger = logging.getLogger(__name__)


FEEDBACK_CURATOR_ENABLED = os.environ.get("ENABLE_FEEDBACK_CURATOR", "1") not in (
    "0",
    "false",
    "",
)
FEEDBACK_CURATOR_INTERVAL_SECONDS = int(
    os.environ.get("FEEDBACK_CURATOR_INTERVAL_SECONDS", "21600")
)
HARD_NEGATIVE_DATASET_NAME = os.environ.get(
    "HARD_NEGATIVE_DATASET_NAME", "hard-negatives"
)


def _snapshot_disk_path(snapshot_url: str | None) -> str | None:
    if not snapshot_url or not snapshot_url.startswith("/snapshots/"):
        return None
    base = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
    return os.path.join(base, snapshot_url[len("/snapshots/") :])


async def _get_or_create_hard_neg_dataset(db, *, company_id: UUID):
    from app.models.ai_studio import Dataset

    name = f"{HARD_NEGATIVE_DATASET_NAME}"
    existing = await db.scalar(
        select(Dataset).where(Dataset.company_id == company_id, Dataset.name == name)
    )
    if existing is not None:
        return existing

    datasets_root = os.environ.get("DATASETS_DIR", "/app/datasets")
    storage_path = os.path.join(datasets_root, str(company_id), uuid4().hex[:12])
    os.makedirs(os.path.join(storage_path, "images"), exist_ok=True)
    os.makedirs(os.path.join(storage_path, "labels"), exist_ok=True)

    ds = Dataset(
        company_id=company_id,
        name=name,
        description="Auto-curated hard negatives from false-positive feedback",
        category="active-learning",
        image_count=0,
        storage_path=storage_path,
        status="ready",
    )
    db.add(ds)
    await db.flush()
    return ds


async def _curate_once() -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import DatasetImage
    from app.models.event import Event
    from app.models.event_feedback import EventFeedback

    cutoff = datetime.now(UTC) - timedelta(days=7)

    async with AsyncSessionLocal() as db:
        rows = (
            (
                await db.execute(
                    select(EventFeedback)
                    .where(
                        EventFeedback.verdict == "false_positive",
                        EventFeedback.sent_to_dataset_id.is_(None),
                        EventFeedback.created_at >= cutoff,
                    )
                    .order_by(EventFeedback.created_at.asc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )

        for fb in rows:
            event = await db.scalar(select(Event).where(Event.id == fb.event_id))
            if event is None or not event.snapshot_url:
                continue
            src = _snapshot_disk_path(event.snapshot_url)
            if not src or not os.path.isfile(src):
                continue
            try:
                ds = await _get_or_create_hard_neg_dataset(db, company_id=fb.company_id)
                if not ds.storage_path:
                    continue
                images_dir = os.path.join(ds.storage_path, "images")
                labels_dir = os.path.join(ds.storage_path, "labels")
                os.makedirs(images_dir, exist_ok=True)
                os.makedirs(labels_dir, exist_ok=True)
                ext = os.path.splitext(src)[1] or ".jpg"
                name = f"fp_{fb.event_id.hex[:12]}{ext}"
                dst = os.path.join(images_dir, name)
                shutil.copy2(src, dst)
                # empty labels = no objects → hard negative
                with open(
                    os.path.join(labels_dir, os.path.splitext(name)[0] + ".txt"), "w"
                ) as f:
                    f.write("")
                img = DatasetImage(
                    dataset_id=ds.id,
                    file_path=dst,
                    label="hard_negative",
                    annotations={
                        "hard_negative": True,
                        "from_event": str(fb.event_id),
                        "labels": [],
                        "bboxes": [],
                    },
                )
                db.add(img)
                ds.image_count = (ds.image_count or 0) + 1
                fb.sent_to_dataset_id = ds.id
            except Exception:
                logger.exception("Hard-negative curation failed for feedback %s", fb.id)

        await db.commit()
        logger.info("Hard-negative curator processed %d feedback rows", len(rows))


async def _loop() -> None:
    while True:
        try:
            await _curate_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("feedback_curator loop error")
        await asyncio.sleep(FEEDBACK_CURATOR_INTERVAL_SECONDS)


async def start_feedback_curator() -> asyncio.Task | None:
    if not FEEDBACK_CURATOR_ENABLED:
        logger.info("feedback_curator disabled by ENABLE_FEEDBACK_CURATOR")
        return None
    return asyncio.create_task(_loop(), name="feedback_curator")
