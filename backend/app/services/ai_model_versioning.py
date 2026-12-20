"""เก็บประวัติ path น้ำหนักเมื่อเปลี่ยน `file_path` — ใช้ร่วม tenant + superadmin.

Version metadata format (per entry in ``config.previous_file_paths``):
    {"path": str, "changed_at": str (ISO), "changed_by": str|None, "label": str|None}

Backward-compatible: entries ที่เป็น bare ``str`` จะถูก normalise เป็น dict อัตโนมัติ.
"""

from __future__ import annotations

import hashlib
import logging
import os
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vision import AIModel, AIModelVersion

logger = logging.getLogger(__name__)

_MAX_PREVIOUS = 20


def _normalize_entry(raw: Any) -> dict[str, Any] | None:
    """แปลง entry ใน ``previous_file_paths`` — รองรับทั้ง str เก่า และ dict ใหม่."""
    if isinstance(raw, dict) and raw.get("path"):
        return raw
    if isinstance(raw, str) and raw.strip():
        return {
            "path": raw.strip(),
            "changed_at": None,
            "changed_by": None,
            "label": None,
        }
    return None


def _enrich_entry(
    file_path: str,
    *,
    changed_by: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    return {
        "path": file_path.strip(),
        "changed_at": datetime.now(UTC).isoformat(),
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
    """ถ้า `new_file_path` ต่างจากค่าปัจจุบันและมี path เดิม — append เข้า `config.previous_file_paths`.

    Phase 3.7: callers that have an :class:`AsyncSession` available should also
    call :func:`record_version_row` after persisting ``model.file_path`` so the
    new ``ai_model_versions`` table stays in sync. This helper continues to
    update the legacy JSONB so reads keep working during the transition.
    """
    if new_file_path is None:
        return
    old = (model.file_path or "").strip()
    if not old or str(new_file_path).strip() == old:
        return
    cfg: dict[str, Any] = dict(model.config) if isinstance(model.config, dict) else {}
    prev_list = cfg.get("previous_file_paths")
    if not isinstance(prev_list, list):
        prev_list = []
    prev_list = [e for raw in prev_list if (e := _normalize_entry(raw)) is not None]
    prev_list.append(
        _enrich_entry(
            old,
            changed_by=str(changed_by_user_id) if changed_by_user_id else None,
            label=label,
        ),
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
            _enrich_entry(
                old,
                changed_by=str(changed_by_user_id) if changed_by_user_id else None,
                label="pre-rollback",
            ),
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


def file_size_bytes(path: str | None) -> int | None:
    """Return on-disk size in bytes for an existing weight file, else ``None``."""
    if not path:
        return None
    p = path.strip()
    if not p or not os.path.isfile(p):
        return None
    try:
        return os.path.getsize(p)
    except OSError:
        return None


def file_sha256(path: str | None, *, chunk_size: int = 1 << 20) -> str | None:
    """Compute SHA-256 of a weight file for the version-history UI.

    Hashes are cached per-path for the duration of the process — model weight
    files are typically immutable once written under their UUID-suffixed
    filename, so re-reading large ``.pt`` blobs on every API call would be
    pointlessly expensive.
    """
    if not path:
        return None
    p = path.strip()
    if not p or not os.path.isfile(p):
        return None
    cache = _sha_cache
    cached = cache.get(p)
    if cached is not None:
        return cached
    try:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                h.update(chunk)
        digest = h.hexdigest()
    except OSError:
        return None
    cache[p] = digest
    return digest


# Module-level cache keyed by absolute path. Bounded in practice by the number
# of distinct weight files referenced by ``AIModel.config.previous_file_paths``.
_sha_cache: dict[str, str] = {}


# ── Phase 3.7 — first-class ``ai_model_versions`` table (dual-write) ────────


async def record_version_row(
    db: AsyncSession,
    *,
    ai_model: AIModel,
    file_path: str,
    source: str = "upload",
    label: str | None = None,
    trained_from_job_id: UUID | None = None,
    created_by_user_id: UUID | None = None,
    set_current: bool = True,
    class_list: list[str] | None = None,
    dataset_version_id: UUID | None = None,
) -> AIModelVersion | None:
    """Insert a row into ``ai_model_versions`` mirroring ``file_path``.

    Best-effort: returns ``None`` if the new table isn't available yet (e.g.
    SQLite test fixture without the migration applied) so callers can keep
    dual-writing without forcing a hard dependency.
    """
    path = (file_path or "").strip()
    if not path:
        return None
    try:
        if set_current:
            await db.execute(
                update(AIModelVersion)
                .where(AIModelVersion.ai_model_id == ai_model.id)
                .values(is_current=False)
            )
        row = AIModelVersion(
            ai_model_id=ai_model.id,
            version_label=label,
            file_path=path,
            file_sha256=file_sha256(path),
            file_size_bytes=file_size_bytes(path),
            source=source,
            trained_from_job_id=trained_from_job_id,
            created_by_user_id=created_by_user_id,
            is_current=set_current,
            class_list=class_list,
            dataset_version_id=dataset_version_id,
        )
        db.add(row)
        await db.flush()
        return row
    except Exception:
        logger.exception(
            "record_version_row(%s, %s) failed — continuing with legacy JSONB only",
            ai_model.id,
            path,
        )
        return None


def validate_weight_file(path: str) -> bool:
    """Best-effort ``torch.load`` smoke test for uploaded ``.pt`` weights.

    Soft validation — only runs when ``WEIGHT_VALIDATION_STRICT=1`` in the
    environment, so tests and existing dev flows that upload non-weight bytes
    (e.g. unit-test fixtures, custom serialization formats) continue to work.
    Returns ``True`` unless strict mode is on AND torch rejects the file.
    """
    if not path or not os.path.isfile(path):
        return False
    if os.environ.get("WEIGHT_VALIDATION_STRICT", "0") not in ("1", "true", "yes"):
        return True
    if not path.lower().endswith((".pt", ".pth")):
        return True
    try:
        import torch  # type: ignore[import-not-found]

        torch.load(path, map_location="cpu", weights_only=True)
        return True
    except ModuleNotFoundError:
        return True
    except Exception:
        logger.warning("torch.load(%s) rejected the uploaded weight file", path)
        return False


def collect_orphan_weights(
    *, base_dirs: list[str], referenced_paths: set[str]
) -> list[str]:
    """Return weight files under ``base_dirs`` that aren't referenced anywhere.

    Used by the scheduled cleanup task — the caller decides whether to actually
    delete the returned paths (after a grace period) or just surface them in a
    dashboard for review.
    """
    referenced = {os.path.abspath(p) for p in referenced_paths if p}
    out: list[str] = []
    for base in base_dirs:
        if not base or not os.path.isdir(base):
            continue
        for root, _dirs, files in os.walk(base):
            for name in files:
                if not name.lower().endswith((".pt", ".pth", ".onnx", ".engine")):
                    continue
                abs_path = os.path.abspath(os.path.join(root, name))
                if abs_path not in referenced:
                    out.append(abs_path)
    return out
