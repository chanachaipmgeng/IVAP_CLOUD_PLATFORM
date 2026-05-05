"""เก็บประวัติ path น้ำหนักเมื่อเปลี่ยน `file_path` — ใช้ร่วม tenant + superadmin.

Version metadata format (per entry in ``config.previous_file_paths``):
    {"path": str, "changed_at": str (ISO), "changed_by": str|None, "label": str|None}

Backward-compatible: entries ที่เป็น bare ``str`` จะถูก normalise เป็น dict อัตโนมัติ.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.models.vision import AIModel

_MAX_PREVIOUS = 20


def _normalize_entry(raw: Any) -> dict[str, Any] | None:
    """แปลง entry ใน ``previous_file_paths`` — รองรับทั้ง str เก่า และ dict ใหม่."""
    if isinstance(raw, dict) and raw.get("path"):
        return raw
    if isinstance(raw, str) and raw.strip():
        return {"path": raw.strip(), "changed_at": None, "changed_by": None, "label": None}
    return None


def _enrich_entry(
    file_path: str,
    *,
    changed_by: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    return {
        "path": file_path.strip(),
        "changed_at": datetime.now(timezone.utc).isoformat(),
        "changed_by": changed_by,
        "label": label,
    }


def append_previous_file_path_on_change(
    model: AIModel,
    new_file_path: str | None,
    *,
    changed_by_user_id: UUID | str | None = None,
    label: str | None = None,
) -> None:
    """ถ้า `new_file_path` ต่างจากค่าปัจจุบันและมี path เดิม — append เข้า `config.previous_file_paths`."""
    if new_file_path is None:
        return
    old = (model.file_path or "").strip()
    if not old or str(new_file_path).strip() == old:
        return
    cfg: dict[str, Any] = dict(model.config) if isinstance(model.config, dict) else {}
    prev_list = cfg.get("previous_file_paths")
    if not isinstance(prev_list, list):
        prev_list = []
    # Normalise legacy bare-string entries
    prev_list = [e for raw in prev_list if (e := _normalize_entry(raw)) is not None]
    prev_list.append(
        _enrich_entry(old, changed_by=str(changed_by_user_id) if changed_by_user_id else None, label=label),
    )
    cfg["previous_file_paths"] = prev_list[-_MAX_PREVIOUS:]
    model.config = cfg


def rollback_to_version(
    model: AIModel,
    target_path: str,
    *,
    changed_by_user_id: UUID | str | None = None,
) -> bool:
    """Rollback ``model.file_path`` ไปยัง ``target_path`` ที่อยู่ใน history.

    1. เก็บ current path เข้า history (เหมือน append)
    2. ตั้ง ``file_path`` เป็น ``target_path``
    3. ลบ ``target_path`` ออกจาก history (ป้องกัน duplicate)

    Returns ``True`` ถ้า rollback สำเร็จ.
    """
    target = target_path.strip()
    if not target:
        return False

    cfg: dict[str, Any] = dict(model.config) if isinstance(model.config, dict) else {}
    prev_list = cfg.get("previous_file_paths")
    if not isinstance(prev_list, list):
        prev_list = []

    prev_list = [e for raw in prev_list if (e := _normalize_entry(raw)) is not None]

    # ตรวจว่า target อยู่ใน history
    found = any(e["path"] == target for e in prev_list)
    if not found:
        return False

    # เก็บ current path เข้า history
    old = (model.file_path or "").strip()
    if old and old != target:
        prev_list.append(
            _enrich_entry(old, changed_by=str(changed_by_user_id) if changed_by_user_id else None, label="pre-rollback"),
        )

    # ลบ target ออกจาก history (ป้องกัน duplicate)
    prev_list = [e for e in prev_list if e["path"] != target]

    cfg["previous_file_paths"] = prev_list[-_MAX_PREVIOUS:]
    model.config = cfg
    model.file_path = target
    return True


def check_file_exists(path: str | None) -> bool:
    """ตรวจว่าไฟล์น้ำหนักยังอยู่บนดิสก์หรือไม่."""
    if not path:
        return False
    p = path.strip()
    if not p:
        return False
    return os.path.isfile(p)
