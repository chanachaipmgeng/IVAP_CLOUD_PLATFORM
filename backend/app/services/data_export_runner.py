"""Build tenant export files on disk (events / users / GDPR bundle)."""

from __future__ import annotations

import asyncio
import json
import zipfile
from datetime import datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.governance import DataExportJob
from app.models.user import User
from app.models.vision import Camera
from app.utils.runtime_paths import resolve_writable_dir

MAX_EVENTS_ROWS = 50_000


def _exports_root() -> Path:
    return Path(resolve_writable_dir("EXPORTS_DIR"))


def _serialize_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


async def _export_events(
    db: AsyncSession, company_id: UUID, filters: dict | None
) -> list[dict]:
    query = select(Event).where(Event.company_id == company_id)
    status = (filters or {}).get("status")
    if status:
        query = query.where(Event.status == status)
    result = await db.execute(
        query.order_by(Event.created_at.desc()).limit(MAX_EVENTS_ROWS)
    )
    rows = []
    for ev in result.scalars().all():
        rows.append(
            {
                "id": str(ev.id),
                "event_type": ev.event_type,
                "status": ev.status,
                "severity": getattr(ev, "severity", None),
                "camera_id": str(ev.camera_id) if ev.camera_id else None,
                "pipeline_id": str(ev.pipeline_id) if ev.pipeline_id else None,
                "snapshot_url": ev.snapshot_url,
                "clip_url": ev.clip_url,
                "created_at": _serialize_dt(ev.created_at),
                "payload": ev.payload,
            }
        )
    return rows


async def _export_users(db: AsyncSession, company_id: UUID) -> list[dict]:
    result = await db.execute(select(User).where(User.company_id == company_id))
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role.value if hasattr(u.role, "value") else str(u.role),
            "is_active": u.is_active,
            "created_at": _serialize_dt(u.created_at),
        }
        for u in result.scalars().all()
    ]


async def _export_cameras(db: AsyncSession, company_id: UUID) -> list[dict]:
    result = await db.execute(select(Camera).where(Camera.company_id == company_id))
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "protocol": c.protocol,
            "external_id": getattr(c, "external_id", None),
            "tags": getattr(c, "tags", None),
            "is_active": c.is_active,
            "connectivity_status": getattr(c, "connectivity_status", None),
            "created_at": _serialize_dt(c.created_at),
        }
        for c in result.scalars().all()
    ]


async def _export_company(db: AsyncSession, company_id: UUID) -> dict:
    from app.models.tenant import Company, Location

    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if company is None:
        return {}
    loc_result = await db.execute(
        select(Location).where(Location.company_id == company_id)
    )
    locations = [
        {
            "id": str(loc.id),
            "name": loc.name,
            "address": loc.address,
            "is_active": loc.is_active,
            "created_at": _serialize_dt(loc.created_at),
        }
        for loc in loc_result.scalars().all()
    ]
    return {
        "id": str(company.id),
        "name": company.name,
        "slug": company.slug,
        "plan_tier": company.plan_tier,
        "legal_name": company.legal_name,
        "contact_email": company.contact_email,
        "locale": company.locale,
        "created_at": _serialize_dt(company.created_at),
        "locations": locations,
    }


async def _export_users_scoped(
    db: AsyncSession, company_id: UUID, user_id: UUID | None
) -> list[dict]:
    rows = await _export_users(db, company_id)
    if user_id is None:
        return rows
    uid = str(user_id)
    return [r for r in rows if r["id"] == uid]


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_zip(path: Path, members: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, payload in members.items():
            zf.writestr(name, json.dumps(payload, ensure_ascii=False, indent=2))


async def run_export_job(db: AsyncSession, job: DataExportJob) -> str:
    """Produce export artifact; return public URL path under ``/exports/``."""
    root = _exports_root()
    company_dir = root / str(job.company_id)
    company_dir.mkdir(parents=True, exist_ok=True)

    export_type = (job.export_type or "").strip().lower()
    filters = job.filter if isinstance(job.filter, dict) else None

    if export_type == "events":
        data = await _export_events(db, job.company_id, filters)
        filename = f"{job.id}.json"
        path = company_dir / filename
        await asyncio.to_thread(_write_json, path, data)
        return f"/exports/{job.company_id}/{filename}"

    if export_type == "users":
        data = await _export_users(db, job.company_id)
        filename = f"{job.id}.json"
        path = company_dir / filename
        await asyncio.to_thread(_write_json, path, data)
        return f"/exports/{job.company_id}/{filename}"

    if export_type in ("gdpr_full", "gdpr", "pdpa_full", "pdpa"):
        subject_raw = (filters or {}).get("subject_user_id") or (filters or {}).get(
            "user_id"
        )
        subject_id: UUID | None = None
        if subject_raw:
            subject_id = UUID(str(subject_raw))
        events = await _export_events(db, job.company_id, filters)
        users = await _export_users_scoped(db, job.company_id, subject_id)
        cameras = await _export_cameras(db, job.company_id)
        company = await _export_company(db, job.company_id)
        filename = f"{job.id}.zip"
        path = company_dir / filename
        bundle = {
            "manifest.json": {
                "export_type": export_type,
                "company_id": str(job.company_id),
                "subject_user_id": str(subject_id) if subject_id else None,
                "generated_at": datetime.now().astimezone().isoformat(),
            },
            "company.json": company,
            "events.json": events,
            "users.json": users,
            "cameras.json": cameras,
        }
        await asyncio.to_thread(_write_zip, path, bundle)
        return f"/exports/{job.company_id}/{filename}"

    raise ValueError(f"Unsupported export_type: {job.export_type}")
