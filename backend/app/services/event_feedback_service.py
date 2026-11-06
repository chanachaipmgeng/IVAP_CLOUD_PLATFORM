"""Service for `event_feedback` and `Event → Dataset` bridge (Phase 1.3)."""

from __future__ import annotations

import logging
import os
import shutil
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_studio import Dataset, DatasetImage
from app.models.event import Event
from app.models.event_feedback import EventFeedback

logger = logging.getLogger(__name__)


def _snapshot_disk_path(snapshot_url: str | None) -> str | None:
    """Map ``/snapshots/<file>.jpg`` URL → disk path under SNAPSHOTS_DIR."""
    if not snapshot_url:
        return None
    if not snapshot_url.startswith("/snapshots/"):
        return None
    name = snapshot_url[len("/snapshots/") :]
    if "/" in name or "\\" in name:
        return None
    base = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
    return os.path.join(base, name)


async def create_feedback(
    db: AsyncSession,
    *,
    company_id: UUID,
    event_id: UUID,
    verdict: str,
    reviewer_user_id: UUID | None,
    corrected_labels: list[dict[str, Any]] | None,
    notes: str | None,
) -> EventFeedback:
    # Lightweight tenant check: event must belong to the same company
    event = await db.scalar(
        select(Event).where(Event.id == event_id, Event.company_id == company_id)
    )
    if event is None:
        raise ValueError("event_not_found_in_tenant")

    row = EventFeedback(
        company_id=company_id,
        event_id=event_id,
        event_created_at=event.created_at,
        reviewer_user_id=reviewer_user_id,
        verdict=verdict,
        corrected_labels={"items": corrected_labels} if corrected_labels else None,
        notes=notes,
    )
    db.add(row)
    await db.flush()
    await db.commit()
    await db.refresh(row)
    return row


async def list_feedback_for_event(
    db: AsyncSession, *, company_id: UUID, event_id: UUID
) -> list[EventFeedback]:
    rows = (
        (
            await db.execute(
                select(EventFeedback)
                .where(
                    EventFeedback.company_id == company_id,
                    EventFeedback.event_id == event_id,
                )
                .order_by(EventFeedback.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def send_event_to_dataset(
    db: AsyncSession,
    *,
    company_id: UUID,
    event_id: UUID,
    dataset_id: UUID,
    use_corrected_labels: bool = True,
) -> tuple[DatasetImage, int]:
    """Copy event snapshot to dataset folder + write YOLO .txt + DatasetImage row.

    Returns (dataset_image_row, num_annotations_written).
    """
    event = await db.scalar(
        select(Event).where(Event.id == event_id, Event.company_id == company_id)
    )
    if event is None:
        raise ValueError("event_not_found_in_tenant")

    dataset = await db.scalar(
        select(Dataset).where(
            Dataset.id == dataset_id, Dataset.company_id == company_id
        )
    )
    if dataset is None:
        raise ValueError("dataset_not_found_in_tenant")
    if not dataset.storage_path:
        raise ValueError("dataset_has_no_storage_path")

    snap_src = _snapshot_disk_path(event.snapshot_url)
    if snap_src is None or not os.path.isfile(snap_src):
        raise ValueError("event_snapshot_not_found_on_disk")

    images_dir = os.path.join(dataset.storage_path, "images")
    labels_dir = os.path.join(dataset.storage_path, "labels")
    os.makedirs(images_dir, exist_ok=True)
    os.makedirs(labels_dir, exist_ok=True)

    ext = os.path.splitext(snap_src)[1] or ".jpg"
    name = f"ev_{event_id.hex[:12]}_{uuid4().hex[:8]}{ext}"
    dst_image = os.path.join(images_dir, name)
    dst_label = os.path.join(labels_dir, os.path.splitext(name)[0] + ".txt")
    shutil.copy2(snap_src, dst_image)

    # Build YOLO label lines
    annotations: list[dict[str, Any]] = []
    if use_corrected_labels:
        fb = (
            await db.execute(
                select(EventFeedback)
                .where(
                    EventFeedback.company_id == company_id,
                    EventFeedback.event_id == event_id,
                    EventFeedback.verdict == "needs_correction",
                )
                .order_by(EventFeedback.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if fb and fb.corrected_labels:
            items = (
                fb.corrected_labels.get("items")
                if isinstance(fb.corrected_labels, dict)
                else None
            )
            annotations = list(items or [])

    if not annotations:
        # Fall back to event payload detections (x1,y1,x2,y2 normalized 0-1)
        payload = event.payload or {}
        dets = payload.get("detections") or []
        for d in dets:
            label = str(d.get("label") or "")
            bbox = d.get("bbox")
            if not label or not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                continue
            annotations.append({"label": label, "bbox": list(bbox)})

    class_to_id: dict[str, int] = {}
    lines: list[str] = []
    for ann in annotations:
        lbl = str(ann.get("label") or "")
        bbox = ann.get("bbox")
        if not lbl or not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        cls_id = class_to_id.setdefault(lbl, len(class_to_id))
        x1, y1, x2, y2 = [float(v) for v in bbox]
        cx = max(0.0, min(1.0, (x1 + x2) / 2.0))
        cy = max(0.0, min(1.0, (y1 + y2) / 2.0))
        w = max(0.0, min(1.0, x2 - x1))
        h = max(0.0, min(1.0, y2 - y1))
        lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")

    try:
        with open(dst_label, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        logger.exception("Failed to write label .txt %s", dst_label)

    img_row = DatasetImage(
        dataset_id=dataset_id,
        file_path=dst_image,
        label=f"event:{event_id}",
        annotations={
            "from_event": str(event_id),
            "labels": [{"class": k, "id": v} for k, v in class_to_id.items()],
            "bboxes": annotations,
        }
        if annotations
        else {"from_event": str(event_id), "labels": [], "bboxes": []},
    )
    db.add(img_row)

    # Mark linkage on the feedback row (best-effort)
    if use_corrected_labels:
        fb_row = (
            await db.execute(
                select(EventFeedback)
                .where(
                    EventFeedback.company_id == company_id,
                    EventFeedback.event_id == event_id,
                )
                .order_by(EventFeedback.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if fb_row is not None:
            fb_row.sent_to_dataset_id = dataset_id

    # Bump image_count
    dataset.image_count = (dataset.image_count or 0) + 1

    await db.commit()
    await db.refresh(img_row)
    return img_row, len(annotations)
