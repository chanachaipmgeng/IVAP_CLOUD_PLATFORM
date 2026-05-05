import csv
import hashlib
import io
import json as _json
import os
from datetime import date as date_cls
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy import select

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_role, resolve_tenant_company_id_strict as _resolve
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.event import Event
from app.models.user import User
from app.schemas.vision_schema import (
    CameraCreate,
    CameraListResponse,
    CameraPreviewSessionResponse,
    CameraPreviewStartRequest,
    CameraPreviewStopResponse,
    CameraResponse,
    CameraUpdate,
    RecordingChunk,
    RecordingListResponse,
)
from app.services import camera_preview_service, camera_service

router = APIRouter(prefix="/cameras", tags=["Cameras"])


@router.post("", response_model=CameraResponse, status_code=201)
async def create_camera(
    data: CameraCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await camera_service.create_camera(db, data, current_user, redis=redis)


@router.post("/batch", response_model=list[CameraResponse], status_code=201)
async def batch_import_cameras(
    file: UploadFile,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    if not file.filename or not file.filename.endswith('.csv'):
        raise BadRequestException(detail="Only CSV files are supported. Use columns: name, rtsp_url, description")

    content = await file.read()
    text = content.decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(text))

    company_id = _resolve(current_user)
    cameras = []
    for row in reader:
        name = row.get('name', '').strip()
        stream_url = row.get('stream_url', row.get('rtsp_url', '')).strip()
        if not name or not stream_url:
            continue
        protocol = row.get('protocol', 'rtsp').strip() or 'rtsp'
        data = CameraCreate(
            name=name,
            stream_url=stream_url,
            protocol=protocol,
            description=row.get('description', '').strip() or None,
            company_id=company_id,
        )
        cam = await camera_service.create_camera(db, data, current_user, redis=redis)
        cameras.append(cam)

    if not cameras:
        raise BadRequestException(detail="No valid cameras found in CSV file")

    return cameras


@router.get("", response_model=CameraListResponse)
async def list_cameras(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
    q: str | None = Query(default=None, description="Search term"),
    protocol: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    skip: int = Query(default=0, ge=0, description="Offset"),
    limit: int | None = Query(default=None, ge=1, le=500, description="Page size (omit = all)"),
):
    """Paginated camera list with total count. Omit limit to return all records."""
    items, total = await camera_service.list_cameras(
        db, _resolve(current_user, company_id), skip=skip, limit=limit, q=q, protocol=protocol, is_active=is_active
    )
    return CameraListResponse(items=items, total=total)


@router.post(
    "/preview/start",
    response_model=CameraPreviewSessionResponse,
    status_code=201,
)
@limiter.limit("15/minute")
async def start_camera_preview_endpoint(
    request: Request,
    body: CameraPreviewStartRequest,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    """Queue a worker-only preview (no pipeline). Frames: WebSocket ``/ws/camera-preview/{id}``."""
    sid = await camera_preview_service.start_camera_preview(
        redis,
        current_user,
        body.stream_url,
        body.protocol,
        company_id,
    )
    return CameraPreviewSessionResponse(preview_session_id=sid)


@router.post(
    "/preview/{session_id}/stop",
    response_model=CameraPreviewStopResponse,
    summary="Stop camera preview session",
    description=(
        "Deletes Redis preview meta and enqueues ``camera_preview_stop`` for the worker. "
        "Returns JSON (200) so clients can confirm the session id; use 404 when the session "
        "is unknown or already expired."
    ),
)
async def stop_camera_preview_endpoint(
    session_id: UUID,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    await camera_preview_service.stop_camera_preview(
        redis, current_user, session_id, company_id
    )
    return CameraPreviewStopResponse(stopped=True, preview_session_id=session_id)


@router.get("/{camera_id}", response_model=CameraResponse)
async def get_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await camera_service.get_camera(
        db, camera_id, _resolve(current_user, company_id)
    )


@router.get("/{camera_id}/ping")
async def ping_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    """TCP connectivity check สำหรับ RTSP stream URL ของกล้อง (timeout 3s).
    คืน `{ online, latency_ms }` — ไม่ throw error แม้กล้องจะ offline.
    """
    import asyncio
    import time
    from urllib.parse import urlparse

    camera = await camera_service.get_camera(
        db, camera_id, _resolve(current_user, company_id)
    )

    url = camera.stream_url or ""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or (554 if parsed.scheme in ("rtsp", "rtsps") else 80)

    if not host:
        return {"online": False, "latency_ms": None, "error": "invalid_url"}

    try:
        t0 = time.monotonic()
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=3.0,
        )
        latency_ms = round((time.monotonic() - t0) * 1000, 1)
        writer.close()
        await asyncio.wait_for(writer.wait_closed(), timeout=1.0)
        return {"online": True, "latency_ms": latency_ms}
    except (OSError, asyncio.TimeoutError):
        return {"online": False, "latency_ms": None}


@router.post("/{camera_id}/stream-upload", response_model=CameraResponse)
@limiter.limit("10/minute")
async def upload_camera_stream_file(
    request: Request,
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    file: UploadFile = File(...),
    company_id: UUID | None = Query(default=None),
):
    """Upload MP4/WebM/MOV as a file-based camera source (SRS universal camera / VOD test)."""
    cid = _resolve(current_user, company_id)
    raw = await file.read()
    return await camera_service.save_uploaded_stream_file(db, camera_id, cid, raw, file.filename or "")


@router.put("/{camera_id}", response_model=CameraResponse)
async def update_camera(
    camera_id: UUID,
    data: CameraUpdate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    return await camera_service.update_camera(
        db, camera_id, data, _resolve(current_user, company_id), redis=redis
    )


@router.delete("/{camera_id}", status_code=204)
async def delete_camera(
    camera_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    await camera_service.delete_camera(
        db, camera_id, _resolve(current_user, company_id), redis=redis
    )


def _normalize_sort_dt(dt: datetime) -> datetime:
    """ให้เรียงลำดับได้เมื่อมีทั้ง naive (จาก DB บางกรณี) และ aware."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _filesystem_chunk_sort_dt(day: date_cls, start_time_str: str) -> datetime:
    """ใช้เรียงลำดับคลิปในโฟลเดอร์วัน — รวมวันจาก path กับเวลาจากชื่อไฟล์."""
    try:
        parts = start_time_str.split(":")
        if len(parts) >= 3:
            h, mi, sec_part = int(parts[0]), int(parts[1]), parts[2]
            s = int(sec_part.split(".")[0])
            return datetime(day.year, day.month, day.day, h, mi, s, tzinfo=timezone.utc)
    except (ValueError, IndexError):
        pass
    return datetime(day.year, day.month, day.day, 0, 0, 0, tzinfo=timezone.utc)


def _clip_disk_path(clips_dir: str, clip_url: str) -> str | None:
    """Map ``/clips/...`` URL to on-disk path under *clips_dir* (no path traversal)."""
    u = (clip_url or "").strip()
    if not u.startswith("/clips/"):
        return None
    rel = u.removeprefix("/clips/").lstrip("/")
    if not rel or ".." in rel.split("/"):
        return None
    return os.path.normpath(os.path.join(clips_dir, rel))


@router.get("/{camera_id}/recordings", response_model=RecordingListResponse)
async def get_camera_recordings(
    camera_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
    date: str = Query(
        ...,
        description="YYYY-MM-DD — ใช้เป็นโฟลเดอร์วันสำหรับคลิป filesystem; กรอง event ตาม UTC day ถ้าไม่ส่ง start_date/end_date",
    ),
    start_date: datetime | None = Query(
        default=None,
        description="เริ่มช่วงเวลา (รวม) สำหรับคลิปจาก event — ต้องคู่กับ end_date",
    ),
    end_date: datetime | None = Query(
        default=None,
        description="สิ้นสุดช่วงเวลา (ไม่รวม) สำหรับคลิปจาก event — ต้องคู่กับ start_date",
    ),
    skip: int = Query(0, ge=0, description="Offset หลังรวมรายการและเรียงแล้ว"),
    limit: int = Query(50, ge=1, le=500, description="จำนวนรายการต่อหน้า"),
    company_id: UUID | None = None,
    source: Literal["all", "db", "filesystem"] = Query(
        "db",
        description="`db` = เฉพาะ events จาก DB (ไม่สแกนดิสก์ — เหมาะสเกลใหญ่); `all` = โฟลเดอร์วัน + events (ช้า); `filesystem` = เฉพาะไฟล์ในโฟลเดอร์วัน",
    ),
):
    """รายการคลิปสำหรับ Playback: ไฟล์ในโฟลเดอร์วัน + คลิปจาก events.

    Redis cache TTL 30s **ต่อหน้า** (รวม skip/limit) — เก็บเฉพาะ payload ที่ UI ใช้
    ไม่เก็บรายการทั้งหมดก่อน paginate เพื่อลด memory ที่ Redis และขนาด deserialize

    พารามิเตอร์ ``source=db`` เหมาะกับสเกลใหญ่ที่ต้องการลิสต์จากดัชนี DB อย่างเดียว ไม่สแกนโฟลเดอร์คลิปหนัก ๆ
    """
    # Verify camera exists and user has access
    await camera_service.get_camera(db, camera_id, _resolve(current_user, company_id))

    try:
        day = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        raise BadRequestException(detail="Invalid date format; use YYYY-MM-DD") from None

    if (start_date is None) ^ (end_date is None):
        raise BadRequestException(detail="start_date and end_date must be sent together")

    if start_date is not None and end_date is not None:
        if end_date <= start_date:
            raise BadRequestException(detail="end_date must be after start_date")
        ev_start, ev_end = start_date, end_date
    else:
        ev_start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        ev_end = ev_start + timedelta(days=1)

    clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")
    target_dir = os.path.join(clips_dir, str(camera_id), date)

    # ── Redis cache: one key per page (camera+date+range+skip+limit) ──
    _CACHE_TTL = 30
    _ck_raw = (
        f"rec:{camera_id}:{date}:{ev_start.isoformat()}:{ev_end.isoformat()}:"
        f"{source}:{skip}:{limit}"
    )
    _cache_key = "ai_vision:recordings:" + hashlib.sha256(_ck_raw.encode()).hexdigest()[:32]

    try:
        cached = await redis.get(_cache_key)
        if cached:
            raw_s = cached if isinstance(cached, str) else cached.decode()
            return RecordingListResponse.model_validate(_json.loads(raw_s))
    except Exception:
        pass  # cache miss or Redis error → build fresh

    # ── Fast path: source=db → use SQL LIMIT/OFFSET directly ──
    if source == "db":
        from sqlalchemy import func as sa_func  # noqa: E402

        count_stmt = (
            select(sa_func.count())
            .select_from(Event)
            .where(Event.camera_id == camera_id)
            .where(Event.clip_url.isnot(None))
            .where(Event.created_at >= ev_start)
            .where(Event.created_at < ev_end)
        )
        total = (await db.execute(count_stmt)).scalar_one()

        ev_stmt = (
            select(Event.id, Event.clip_url, Event.created_at, Event.event_type)
            .where(Event.camera_id == camera_id)
            .where(Event.clip_url.isnot(None))
            .where(Event.created_at >= ev_start)
            .where(Event.created_at < ev_end)
            .order_by(Event.created_at)
            .offset(skip)
            .limit(limit)
        )
        ev_rows = (await db.execute(ev_stmt)).all()

        items = []
        for ev_id, clip_url, created_at, event_type in ev_rows:
            url = (clip_url or "").strip()
            if not url.startswith("/clips/"):
                continue
            filename = url.rsplit("/", 1)[-1]
            disk = _clip_disk_path(clips_dir, url)
            size_b: int | None = None
            if disk and os.path.isfile(disk):
                size_b = os.path.getsize(disk)
            items.append(
                RecordingChunk(
                    filename=filename,
                    path=url,
                    start_time=created_at.strftime("%H:%M:%S"),
                    size_bytes=size_b,
                    source="event",
                    event_id=ev_id,
                    event_type=event_type,
                    created_at=created_at,
                )
            )
        response = RecordingListResponse(items=items, total=total)

        try:
            await redis.set(_cache_key, response.model_dump_json(), ex=_CACHE_TTL)
        except Exception:
            pass
        return response

    # ── Combined path: source=all or source=filesystem ──
    # Lightweight rows: (sort_dt, filename, source, path, size_bytes, start_time_str,
    #                   event_id|None, event_type|None, created_at|None)
    light: list[
        tuple[
            datetime,
            str,
            str,
            str,
            int | None,
            str,
            UUID | None,
            str | None,
            datetime | None,
        ]
    ] = []
    seen_paths: set[str] = set()

    if source != "db" and os.path.isdir(target_dir):
        with os.scandir(target_dir) as it:
            for entry in it:
                if entry.is_file() and entry.name.endswith((".mp4", ".ts", ".webm", ".mkv")):
                    try:
                        path_stat = entry.stat()
                        size_b = path_stat.st_size
                    except Exception:
                        size_b = 0

                    f = entry.name
                    try:
                        start_time_str = f.split(".")[0].replace("_", ":")
                        if len(start_time_str) != 8:
                            start_time_str = "00:00:00"
                    except Exception:
                        start_time_str = "00:00:00"

                    rel_path = f"/clips/{camera_id}/{date}/{f}"
                    sort_dt = _filesystem_chunk_sort_dt(day, start_time_str)
                    light.append(
                        (sort_dt, f, "filesystem", rel_path, size_b, start_time_str, None, None, None)
                    )
                    seen_paths.add(rel_path)

    if source != "filesystem":
        ev_stmt = (
            select(Event.id, Event.clip_url, Event.created_at, Event.event_type)
            .where(Event.camera_id == camera_id)
            .where(Event.clip_url.isnot(None))
            .where(Event.created_at >= ev_start)
            .where(Event.created_at < ev_end)
            .order_by(Event.created_at)
        )
        ev_result = await db.execute(ev_stmt)
    else:
        ev_result = None

    if ev_result is not None:
        for ev_id, clip_url, created_at, event_type in ev_result.all():
            url = (clip_url or "").strip()
            if not url.startswith("/clips/"):
                continue
            if url in seen_paths:
                continue
            filename = url.rsplit("/", 1)[-1]
            disk = _clip_disk_path(clips_dir, url)
            size_b = None
            if disk and os.path.isfile(disk):
                size_b = os.path.getsize(disk)
            start_time_str = created_at.strftime("%H:%M:%S")
            light.append(
                (
                    created_at,
                    filename,
                    "event",
                    url,
                    size_b,
                    start_time_str,
                    ev_id,
                    event_type,
                    created_at,
                )
            )
            seen_paths.add(url)

    light.sort(key=lambda t: (_normalize_sort_dt(t[0]), t[1]))
    total = len(light)
    page = light[skip : skip + limit]
    items = [
        RecordingChunk(
            filename=t[1],
            path=t[3],
            start_time=t[5],
            size_bytes=t[4],
            source="filesystem" if t[2] == "filesystem" else "event",
            event_id=t[6],
            event_type=t[7],
            created_at=t[8],
        )
        for t in page
    ]
    response = RecordingListResponse(items=items, total=total)

    try:
        await redis.set(
            _cache_key,
            response.model_dump_json(),
            ex=_CACHE_TTL,
        )
    except Exception:
        pass

    return response
