import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.tenant import Location
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelUpdate,
    AIModelVersionsResponse,
    CameraCreate,
    CameraUpdate,
)
from app.services import company_quota_service
from app.services.redis_service import RedisService
from app.utils.runtime_paths import resolve_writable_dir
from app.utils.browser_feed import (
    format_browser_stream_url,
    is_browser_protocol,
    parse_browser_feed_id,
)


def _resolve_company_id(user: User, requested_company_id: UUID | None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        if requested_company_id is None:
            raise BadRequestException(detail="company_id is required for superadmin")
        return requested_company_id
    if user.company_id is None:
        raise ForbiddenException(detail="User has no company assigned")
    return user.company_id


# ── Camera CRUD ──

async def create_camera(
    db: AsyncSession,
    data: CameraCreate,
    user: User,
    redis: aioredis.Redis | None = None,
) -> Camera:
    company_id = _resolve_company_id(user, data.company_id)

    await company_quota_service.assert_can_add_camera(db, company_id)

    if data.location_id:
        loc_result = await db.execute(
            select(Location).where(
                Location.id == data.location_id,
                Location.company_id == company_id,
            )
        )
        if loc_result.scalar_one_or_none() is None:
            raise BadRequestException(
                detail="Location not found or does not belong to this company"
            )

    stream_url = (data.stream_url or "").strip()
    protocol = data.protocol
    if is_browser_protocol(protocol):
        if not stream_url:
            stream_url = format_browser_stream_url(uuid4())
        else:
            parsed = parse_browser_feed_id(stream_url)
            if not parsed:
                raise BadRequestException(detail="Invalid browser stream_url")
            stream_url = format_browser_stream_url(UUID(parsed))
        if redis is None:
            raise BadRequestException(
                detail="Redis is required to register a browser camera feed"
            )

    camera = Camera(
        company_id=company_id,
        location_id=data.location_id,
        name=data.name,
        stream_url=stream_url if is_browser_protocol(protocol) else data.stream_url.strip(),
        protocol=protocol,
        description=data.description,
        map_pos_x=data.map_pos_x,
        map_pos_y=data.map_pos_y,
        latitude=data.latitude,
        longitude=data.longitude,
        force_hls=data.force_hls,
        is_active=data.is_active,
        external_id=data.external_id,
        tags=data.tags,
    )
    db.add(camera)
    await db.flush()
    await db.refresh(camera)

    if is_browser_protocol(protocol) and redis is not None:
        feed_id = parse_browser_feed_id(camera.stream_url)
        if feed_id:
            await RedisService(redis).set_browser_feed_meta(
                feed_id, str(company_id), str(camera.id)
            )

    return camera


async def get_camera(db: AsyncSession, camera_id: UUID, company_id: UUID) -> Camera:
    result = await db.execute(
        select(Camera).where(Camera.id == camera_id, Camera.company_id == company_id)
    )
    camera = result.scalar_one_or_none()
    if camera is None:
        raise NotFoundException(detail="Camera not found")
    return camera


async def list_cameras(
    db: AsyncSession,
    company_id: UUID,
    skip: int = 0,
    limit: int | None = None,
    q: str | None = None,
    protocol: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Camera], int]:
    """คืน (items, total) — ถ้าไม่ส่ง limit จะคืน records ทั้งหมด (backward-compat)."""
    from sqlalchemy import func as sa_func, or_, and_
    base_where = Camera.company_id == company_id

    conds = [base_where]
    if protocol:
        conds.append(Camera.protocol == protocol)
    if is_active is not None:
        conds.append(Camera.is_active == is_active)
    if q:
        q_lower = q.lower()
        conds.append(or_(
            sa_func.lower(Camera.name).contains(q_lower),
            sa_func.lower(Camera.stream_url).contains(q_lower)
        ))

    final_where = and_(*conds) if len(conds) > 1 else conds[0]

    count_result = await db.execute(
        select(sa_func.count()).select_from(Camera).where(final_where)
    )
    total = count_result.scalar_one()

    query = select(Camera).where(final_where).order_by(Camera.created_at.desc()).offset(skip)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def stop_running_pipelines_for_camera(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
    redis: aioredis.Redis,
) -> int:
    """Stop worker tasks for every running pipeline bound to this camera."""
    result = await db.execute(
        select(Pipeline).where(
            Pipeline.camera_id == camera_id,
            Pipeline.status == "running",
        )
    )
    pipes = list(result.scalars().all())
    if not pipes:
        return 0

    svc = RedisService(redis)
    stopped = 0
    for pipe in pipes:
        await svc.enqueue_task(
            json.dumps({"action": "stop", "pipeline_id": str(pipe.id)})
        )
        pipe.status = "stopped"
        pipe.is_active = False
        stopped += 1
        await svc.publish_event(
            json.dumps(
                {
                    "event_type": "PIPELINE_STOPPED",
                    "pipeline_id": str(pipe.id),
                    "company_id": str(company_id),
                    "status": "stopped",
                    "reason": "camera_config_changed",
                }
            )
        )
    await db.flush()
    return stopped


async def update_camera(
    db: AsyncSession,
    camera_id: UUID,
    data: CameraUpdate,
    company_id: UUID,
    redis: aioredis.Redis | None = None,
) -> tuple[Camera, int]:
    camera = await get_camera(db, camera_id, company_id)
    old_stream_url = camera.stream_url
    old_protocol = camera.protocol
    old_is_active = camera.is_active
    old_feed_id = (
        parse_browser_feed_id(camera.stream_url)
        if is_browser_protocol(camera.protocol)
        else None
    )

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(camera, field, value)

    if is_browser_protocol(camera.protocol):
        parsed = parse_browser_feed_id((camera.stream_url or "").strip())
        if not parsed:
            camera.stream_url = format_browser_stream_url(uuid4())
        else:
            camera.stream_url = format_browser_stream_url(UUID(parsed))
        if redis is None:
            raise BadRequestException(
                detail="Redis is required when protocol is browser"
            )

    await db.flush()
    await db.refresh(camera)

    new_feed_id = (
        parse_browser_feed_id(camera.stream_url)
        if is_browser_protocol(camera.protocol)
        else None
    )
    if redis is not None:
        svc = RedisService(redis)
        if old_feed_id and (
            new_feed_id != old_feed_id or not is_browser_protocol(camera.protocol)
        ):
            await svc.delete_browser_feed_meta(old_feed_id)
        if new_feed_id and is_browser_protocol(camera.protocol):
            await svc.set_browser_feed_meta(
                new_feed_id, str(company_id), str(camera.id)
            )

    pipelines_stopped = 0
    stream_changed = (
        camera.stream_url != old_stream_url or camera.protocol != old_protocol
    )
    newly_disabled = old_is_active and not camera.is_active
    if redis is not None and (stream_changed or newly_disabled):
        pipelines_stopped = await stop_running_pipelines_for_camera(
            db, camera_id, company_id, redis
        )

    return camera, pipelines_stopped


async def restore_browser_feed_meta_if_missing(
    db: AsyncSession,
    redis: aioredis.Redis,
    feed_id: str,
    jwt_company_id: str | None,
    role: str | None,
) -> bool:
    """
    If Redis lost ``browser_feed_meta`` (flush / TTL / รีสตาร์ท) แต่กล้องยังอยู่ใน DB —
    เขียน meta ใหม่เพื่อให้ ``/ws/browser-ingest`` ผ่านการตรวจสิทธิ์ได้
    """
    fid = (feed_id or "").strip()
    if not fid:
        return False

    stmt = select(Camera).where(Camera.protocol == "browser")
    if role != UserRole.SUPERADMIN.value:
        if jwt_company_id is None:
            return False
        try:
            cid = UUID(str(jwt_company_id))
        except (ValueError, TypeError):
            return False
        stmt = stmt.where(Camera.company_id == cid)

    result = await db.execute(stmt)
    svc = RedisService(redis)
    for cam in result.scalars().all():
        parsed = parse_browser_feed_id(cam.stream_url)
        if not parsed:
            continue
        if parsed.lower() != fid.lower():
            continue
        await svc.set_browser_feed_meta(parsed, str(cam.company_id), str(cam.id))
        return True
    return False


async def delete_camera(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
    redis: aioredis.Redis | None = None,
) -> None:
    camera = await get_camera(db, camera_id, company_id)
    old_feed_id = (
        parse_browser_feed_id(camera.stream_url)
        if is_browser_protocol(camera.protocol)
        else None
    )
    _remove_preview_image_file(camera.preview_image_url)
    await db.delete(camera)
    await db.flush()
    if redis is not None and old_feed_id:
        await RedisService(redis).delete_browser_feed_meta(old_feed_id)


ALLOWED_VIDEO_UPLOAD_EXT = frozenset({".mp4", ".webm", ".mov"})
ALLOWED_PREVIEW_IMAGE_EXT = frozenset({".jpg", ".jpeg", ".png", ".webp"})
_MAX_UPLOAD = int(os.environ.get("MAX_CAMERA_UPLOAD_BYTES", str(500 * 1024 * 1024)))
_MAX_PREVIEW_IMAGE = 5 * 1024 * 1024


def _camera_preview_dir() -> str:
    return resolve_writable_dir("CAMERA_PREVIEW_DIR")


def _camera_streams_dir() -> str:
    return resolve_writable_dir("CAMERA_STREAMS_DIR")


def _remove_preview_image_file(preview_image_url: str | None) -> None:
    if not preview_image_url or not preview_image_url.startswith("/camera-previews/"):
        return
    fpath = os.path.join(_camera_preview_dir(), os.path.basename(preview_image_url))
    try:
        if os.path.isfile(fpath):
            os.remove(fpath)
    except OSError:
        pass


async def upload_preview_image(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
    file_bytes: bytes,
    original_filename: str,
) -> Camera:
    """Save a still frame for grid card thumbnail (``/camera-previews/...``)."""
    camera = await get_camera(db, camera_id, company_id)
    ext = Path(original_filename or "").suffix.lower()
    if ext not in ALLOWED_PREVIEW_IMAGE_EXT:
        raise BadRequestException(detail="Preview image must be jpg, png, or webp")
    if len(file_bytes) > _MAX_PREVIEW_IMAGE:
        raise BadRequestException(detail="Preview image too large (max 5MB)")

    preview_dir = _camera_preview_dir()
    os.makedirs(preview_dir, exist_ok=True)
    fname = f"{camera_id}_{uuid4().hex[:10]}{ext}"
    fpath = os.path.join(preview_dir, fname)
    with open(fpath, "wb") as f:
        f.write(file_bytes)

    _remove_preview_image_file(camera.preview_image_url)
    camera.preview_image_url = f"/camera-previews/{fname}"
    await db.flush()
    await db.refresh(camera)
    return camera


async def save_uploaded_stream_file(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
    file_bytes: bytes,
    original_filename: str,
) -> Camera:
    """Store uploaded VOD under shared volume; set ``protocol=file`` and absolute ``stream_url`` for worker."""
    camera = await get_camera(db, camera_id, company_id)
    suffix = Path(original_filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_UPLOAD_EXT:
        raise BadRequestException(
            detail="Unsupported file type; use .mp4, .webm, or .mov",
        )
    if len(file_bytes) > _MAX_UPLOAD:
        raise BadRequestException(detail="Uploaded file too large")
    dest_dir = Path(_camera_streams_dir()) / str(company_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{camera_id}{suffix}"
    dest.write_bytes(file_bytes)
    posix = str(dest).replace("\\", "/")
    camera.stream_url = posix
    camera.protocol = "file"
    await db.flush()
    await db.refresh(camera)
    return camera


# ── AI Model CRUD ──

async def create_ai_model(db: AsyncSession, data: AIModelCreate, user: User) -> AIModel:
    company_id = _resolve_company_id(user, data.company_id)
    model = AIModel(
        company_id=company_id,
        name=data.name,
        model_type=data.model_type,
        file_path=data.file_path,
        version=data.version,
        config=data.config,
        algorithm_code=data.algorithm_code,
    )
    db.add(model)
    await db.flush()
    await db.refresh(model)
    return model


async def get_ai_model_versions(
    db: AsyncSession, model_id: UUID, company_id: UUID
) -> AIModelVersionsResponse:
    from app.services.ai_model_versioning import (
        _normalize_entry,
        check_file_exists,
        file_sha256,
        file_size_bytes,
    )

    model = await get_ai_model(db, model_id, company_id)
    cfg = model.config if isinstance(model.config, dict) else {}
    raw = cfg.get("previous_file_paths")

    # Backward-compat: ทั้ง str เก่า และ dict ใหม่
    prev_flat: list[str] = []
    entries: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            normed = _normalize_entry(item)
            if normed:
                prev_flat.append(normed["path"])
                entries.append(normed)

    from app.schemas.vision_schema import AIModelVersionEntry

    version_list: list[AIModelVersionEntry] = []
    for e in entries:
        version_list.append(AIModelVersionEntry(
            path=e["path"],
            changed_at=e.get("changed_at"),
            changed_by=e.get("changed_by"),
            label=e.get("label"),
            file_exists=check_file_exists(e["path"]),
            file_size_bytes=file_size_bytes(e["path"]),
            file_sha256=file_sha256(e["path"]),
        ))

    return AIModelVersionsResponse(
        model_id=model.id,
        current_file_path=model.file_path,
        current_file_exists=check_file_exists(model.file_path),
        current_file_size_bytes=file_size_bytes(model.file_path),
        current_file_sha256=file_sha256(model.file_path),
        previous_file_paths=prev_flat,
        versions=version_list,
    )


async def get_ai_model(db: AsyncSession, model_id: UUID, company_id: UUID) -> AIModel:
    result = await db.execute(
        select(AIModel).where(AIModel.id == model_id, AIModel.company_id == company_id)
    )
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundException(detail="AI Model not found")
    return model


# Primary pipeline model types that run face detection / recognition in the worker.
_FACE_MODEL_TYPES = frozenset({"insightface", "face_recognition", "face"})


async def list_ai_models(db: AsyncSession, company_id: UUID) -> list[AIModel]:
    result = await db.execute(
        select(AIModel)
        .where(AIModel.company_id == company_id)
        .order_by(AIModel.created_at.desc())
    )
    from app.utils.model_files import include_in_tenant_ai_model_list

    models = [
        m for m in result.scalars().all()
        if include_in_tenant_ai_model_list(m.model_type, m.file_path)
    ]
    if not any((m.model_type or "").lower() in _FACE_MODEL_TYPES for m in models):
        db.add(
            AIModel(
                company_id=company_id,
                name="InsightFace Recognizer",
                model_type="insightface",
                file_path="buffalo_l",
                version="1.0",
                config={"det_size": [640, 640]},
            )
        )
        await db.flush()
        result = await db.execute(
            select(AIModel)
            .where(AIModel.company_id == company_id)
            .order_by(AIModel.created_at.desc())
        )
        models = [
            m for m in result.scalars().all()
            if include_in_tenant_ai_model_list(m.model_type, m.file_path)
        ]
    return models


async def update_ai_model(
    db: AsyncSession, model_id: UUID, data: AIModelUpdate, company_id: UUID,
    user_id: UUID | None = None,
) -> AIModel:
    from app.services.ai_model_versioning import (
        append_previous_file_path_on_change,
        record_version_row,
    )

    model = await get_ai_model(db, model_id, company_id)
    update_data = data.model_dump(exclude_unset=True)
    new_fp = update_data.get("file_path")
    append_previous_file_path_on_change(model, new_fp, changed_by_user_id=user_id)
    for field, value in update_data.items():
        setattr(model, field, value)
    await db.flush()
    if new_fp:
        await record_version_row(
            db,
            ai_model=model,
            file_path=str(new_fp),
            source="upload",
            created_by_user_id=user_id,
        )
    await db.refresh(model)
    return model

