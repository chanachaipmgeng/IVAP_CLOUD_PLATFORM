import csv
import hashlib
import io
import json as _json
import os
from datetime import UTC, datetime, timedelta
from datetime import date as date_cls
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from sqlalchemy import func as sa_func
from sqlalchemy import select

from app.core.dependencies import (
    CurrentUser,
    DBSession,
    RedisClient,
    require_permission,
)
from app.core.dependencies import (
    resolve_tenant_company_id_strict as _resolve,
)
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.user import User
from app.models.vision import VideoRecording
from app.schemas.enterprise_governance_schema import (
    StreamCredentialStatusResponse,
    StreamCredentialUpsert,
)
from app.schemas.vision_schema import (
    CameraCreate,
    CameraListResponse,
    CameraPreviewSessionResponse,
    CameraPreviewStartRequest,
    CameraPreviewStatusResponse,
    CameraPreviewStopResponse,
    CameraResponse,
    CameraUpdate,
    RecordingChunk,
    RecordingListResponse,
)
from app.services import (
    audit_service,
    camera_connectivity_service,
    camera_preview_service,
    camera_service,
    stream_credential_service,
)
from app.utils.upload_validation import read_video_upload, validate_image_upload

router = APIRouter(prefix="/cameras", tags=["Cameras"])


@router.post("", response_model=CameraResponse, status_code=201)
async def create_camera(
    request: Request,
    data: CameraCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("cameras:write")),
):
    camera = await camera_service.create_camera(db, data, current_user, redis=redis)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="camera.create",
        resource_type="camera",
        resource_id=str(camera.id),
        after_state={"name": camera.name},
    )
    return camera


@router.post("/batch", response_model=list[CameraResponse], status_code=201)
async def batch_import_cameras(
    file: UploadFile,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("cameras:write")),
):
    if not file.filename or not file.filename.endswith(".csv"):
        raise BadRequestException(
            detail="Only CSV files are supported. Use columns: name, rtsp_url, description"
        )

    content = await file.read()
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    company_id = _resolve(current_user)
    cameras = []
    for row in reader:
        name = row.get("name", "").strip()
        stream_url = row.get("stream_url", row.get("rtsp_url", "")).strip()
        if not name or not stream_url:
            continue
        protocol = row.get("protocol", "rtsp").strip() or "rtsp"
        data = CameraCreate(
            name=name,
            stream_url=stream_url,
            protocol=protocol,
            description=row.get("description", "").strip() or None,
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
    limit: int | None = Query(
        default=None, ge=1, le=500, description="Page size (omit = all)"
    ),
):
    """Paginated camera list with total count. Omit limit to return all records."""
    items, total = await camera_service.list_cameras(
        db,
        _resolve(current_user, company_id),
        skip=skip,
        limit=limit,
        q=q,
        protocol=protocol,
        is_active=is_active,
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
    response: Response,
    body: CameraPreviewStartRequest,
    redis: RedisClient,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = None,
):
    """Queue a worker-only preview (no pipeline). Frames: WebSocket ``/ws/camera-preview/{id}``."""
    sid = await camera_preview_service.start_camera_preview(
        redis,
        current_user,
        body.stream_url,
        body.protocol,
        company_id,
        db=db,
        camera_id=body.camera_id,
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
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = None,
):
    await camera_preview_service.stop_camera_preview(
        redis, current_user, session_id, company_id
    )
    return CameraPreviewStopResponse(stopped=True, preview_session_id=session_id)


@router.get(
    "/preview/{session_id}/status",
    response_model=CameraPreviewStatusResponse,
    summary="Poll camera preview worker status",
)
async def get_camera_preview_status_endpoint(
    session_id: UUID,
    redis: RedisClient,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = None,
):
    """While WS is connecting, worker may set ``preview_status=error`` when the stream cannot open."""
    data = await camera_preview_service.get_camera_preview_status(
        redis, current_user, session_id, company_id
    )
    return CameraPreviewStatusResponse(
        preview_session_id=session_id,
        status=data["status"] or "active",
        preview_error=data.get("preview_error"),
    )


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
    """Reachability check for the camera stream URL (RTSP DESCRIBE / HTTP HEAD).

    Returns ``{ online, latency_ms, check?, error? }`` — never raises for offline cameras.
    """
    from app.utils.stream_ping import check_stream_reachability

    camera = await camera_service.get_camera(
        db, camera_id, _resolve(current_user, company_id)
    )
    effective_url = await stream_credential_service.resolve_effective_stream_url(
        db, camera
    )
    result = await check_stream_reachability(
        effective_url,
        protocol=camera.protocol or "rtsp",
        timeout=4.0,
    )
    await camera_connectivity_service.persist_ping_result(db, camera, result)
    await db.commit()
    return result


@router.get(
    "/{camera_id}/stream-credentials", response_model=StreamCredentialStatusResponse
)
async def get_stream_credentials_status(
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _resolve(current_user, company_id)
    await camera_service.get_camera(db, camera_id, cid)
    return await stream_credential_service.get_credential_status(db, camera_id, cid)


@router.put(
    "/{camera_id}/stream-credentials", response_model=StreamCredentialStatusResponse
)
async def upsert_stream_credentials(
    camera_id: UUID,
    data: StreamCredentialUpsert,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _resolve(current_user, company_id)
    camera = await camera_service.get_camera(db, camera_id, cid)
    await stream_credential_service.upsert_stream_credentials(
        db,
        camera,
        username=data.username,
        password=data.password,
    )
    await db.commit()
    return await stream_credential_service.get_credential_status(db, camera_id, cid)


@router.delete("/{camera_id}/stream-credentials", status_code=204)
async def delete_stream_credentials(
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _resolve(current_user, company_id)
    await camera_service.get_camera(db, camera_id, cid)
    await stream_credential_service.delete_stream_credentials(db, camera_id, cid)
    await db.commit()


@router.post("/{camera_id}/stream-upload", response_model=CameraResponse)
@limiter.limit("10/minute")
async def upload_camera_stream_file(
    request: Request,
    response: Response,
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    file: UploadFile = File(...),
    company_id: UUID | None = Query(default=None),
):
    """Upload MP4/WebM/MOV as a file-based camera source (SRS universal camera / VOD test)."""
    cid = _resolve(current_user, company_id)
    raw = await read_video_upload(file)
    return await camera_service.save_uploaded_stream_file(
        db, camera_id, cid, raw, file.filename or ""
    )


@router.post("/{camera_id}/preview-image", response_model=CameraResponse)
@limiter.limit("30/minute")
async def upload_camera_preview_image(
    request: Request,
    response: Response,
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("cameras:write")),
    file: UploadFile = File(...),
    company_id: UUID | None = Query(default=None),
):
    """Upload a still image captured from live preview (grid card thumbnail)."""
    cid = _resolve(current_user, company_id)
    raw = await validate_image_upload(file)
    return await camera_service.upload_preview_image(
        db, camera_id, cid, raw, file.filename or "preview.jpg"
    )


@router.put("/{camera_id}", response_model=CameraResponse)
async def update_camera(
    request: Request,
    camera_id: UUID,
    data: CameraUpdate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = None,
):
    cid = _resolve(current_user, company_id)
    camera, stopped = await camera_service.update_camera(
        db, camera_id, data, cid, redis=redis
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="camera.update",
        resource_type="camera",
        resource_id=str(camera_id),
        company_id=cid,
        detail=data.model_dump(exclude_unset=True, exclude={"password"}, mode="json"),
    )
    return CameraResponse.model_validate(camera).model_copy(
        update={"pipelines_stopped": stopped}
    )


@router.delete("/{camera_id}", status_code=204)
async def delete_camera(
    request: Request,
    camera_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("cameras:write")),
    company_id: UUID | None = None,
):
    cid = _resolve(current_user, company_id)
    await camera_service.delete_camera(db, camera_id, cid, redis=redis)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="camera.delete",
        resource_type="camera",
        resource_id=str(camera_id),
        company_id=cid,
    )


def _normalize_sort_dt(dt: datetime) -> datetime:
    """ให้เรียงลำดับได้เมื่อมีทั้ง naive (จาก DB บางกรณี) และ aware."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _filesystem_chunk_sort_dt(day: date_cls, start_time_str: str) -> datetime:
    """ใช้เรียงลำดับคลิปในโฟลเดอร์วัน — รวมวันจาก path กับเวลาจากชื่อไฟล์."""
    try:
        parts = start_time_str.split(":")
        if len(parts) >= 3:
            h, mi, sec_part = int(parts[0]), int(parts[1]), parts[2]
            s = int(sec_part.split(".")[0])
            return datetime(day.year, day.month, day.day, h, mi, s, tzinfo=UTC)
    except (ValueError, IndexError):
        pass
    return datetime(day.year, day.month, day.day, 0, 0, 0, tzinfo=UTC)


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
):
    """รายการคลิปสำหรับ Playback: ดึงจากดัชนีฐานข้อมูลเต็มรูปแบบ (Enterprise Recording)."""
    await camera_service.get_camera(db, camera_id, _resolve(current_user, company_id))

    try:
        day = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        raise BadRequestException(
            detail="Invalid date format; use YYYY-MM-DD"
        ) from None

    if (start_date is None) ^ (end_date is None):
        raise BadRequestException(
            detail="start_date and end_date must be sent together"
        )

    if start_date is not None and end_date is not None:
        if end_date <= start_date:
            raise BadRequestException(detail="end_date must be after start_date")
        ev_start, ev_end = start_date, end_date
    else:
        ev_start = datetime(day.year, day.month, day.day, tzinfo=UTC)
        ev_end = ev_start + timedelta(days=1)

    _CACHE_TTL = 30
    _ck_raw = f"rec:v2:{camera_id}:{date}:{ev_start.isoformat()}:{ev_end.isoformat()}:{skip}:{limit}"
    _cache_key = (
        "ai_vision:recordings:" + hashlib.sha256(_ck_raw.encode()).hexdigest()[:32]
    )

    try:
        cached = await redis.get(_cache_key)
        if cached:
            raw_s = cached if isinstance(cached, str) else cached.decode()
            return RecordingListResponse.model_validate(_json.loads(raw_s))
    except Exception:
        pass

    count_stmt = (
        select(sa_func.count())
        .select_from(VideoRecording)
        .where(VideoRecording.camera_id == camera_id)
        .where(VideoRecording.created_at >= ev_start)
        .where(VideoRecording.created_at < ev_end)
    )
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = (
        select(VideoRecording)
        .where(VideoRecording.camera_id == camera_id)
        .where(VideoRecording.created_at >= ev_start)
        .where(VideoRecording.created_at < ev_end)
        .order_by(VideoRecording.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()

    items = []
    for row in rows:
        url = (row.file_path or "").strip()
        filename = url.rsplit("/", 1)[-1]

        # Determine event ID from related event if needed (we can fetch it if we want, but for UI we might just use ID)
        chunk_source = "event" if row.recording_type == "event" else "filesystem"
        items.append(
            RecordingChunk(
                filename=filename,
                path=url,
                start_time=row.start_time or row.created_at.strftime("%H:%M:%S"),
                size_bytes=row.size_bytes,
                source=chunk_source,
                event_id=None,
                event_type=row.recording_type,
                created_at=row.created_at,
            )
        )

    response = RecordingListResponse(items=items, total=total)

    try:
        await redis.set(_cache_key, response.model_dump_json(), ex=_CACHE_TTL)
    except Exception:
        pass

    return response
