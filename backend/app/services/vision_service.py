import copy
import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    AppException,
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.pipeline_run_log import PipelineRunLog
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.vision_schema import PipelineCreate, PipelineUpdate
from app.services import (
    company_quota_service,
    setting_service,
    stream_credential_service,
)
from app.services.pipeline_run_log_service import (
    append_pipeline_run_log,
    hash_ai_config,
    resolve_current_ai_model_version_id,
)
from app.services.redis_service import RedisService
from app.utils.pipeline_ai_config import validate_pipeline_ai_config


async def _pipeline_for_api_response(db: AsyncSession, pipeline_id: UUID) -> Pipeline:
    """Reload pipeline with relations so ``PipelineResponse`` denormalized fields do not lazy-load."""
    result = await db.execute(
        select(Pipeline)
        .options(
            selectinload(Pipeline.ai_model),
            selectinload(Pipeline.camera).selectinload(Camera.location),
        )
        .where(Pipeline.id == pipeline_id)
    )
    return result.scalar_one()


def _resolve_company_id(user: User, requested_company_id: UUID | None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        if requested_company_id is None:
            raise BadRequestException(detail="company_id is required for superadmin")
        return requested_company_id
    if user.company_id is None:
        raise ForbiddenException(detail="User has no company assigned")
    return user.company_id


async def create_pipeline(
    db: AsyncSession, data: PipelineCreate, user: User
) -> Pipeline:
    cam_result = await db.execute(select(Camera).where(Camera.id == data.camera_id))
    camera = cam_result.scalar_one_or_none()
    if camera is None:
        raise NotFoundException(detail="Camera not found")

    company_id = _resolve_company_id(user, camera.company_id)
    if camera.company_id != company_id:
        raise ForbiddenException(detail="Camera does not belong to your company")

    model_result = await db.execute(
        select(AIModel).where(
            AIModel.id == data.model_id,
            AIModel.company_id == company_id,
        )
    )
    ai_model = model_result.scalar_one_or_none()
    if ai_model is None:
        raise NotFoundException(detail="AI Model not found")

    await company_quota_service.assert_can_add_pipeline(db, company_id)

    validate_pipeline_ai_config(data.ai_config)
    ai_cfg = data.ai_config
    display_name = (data.name or "").strip() or f"{camera.name} — {ai_model.name}"

    pipeline = Pipeline(
        company_id=company_id,
        name=display_name,
        camera_id=data.camera_id,
        model_id=data.model_id,
        ai_config=ai_cfg,
        config_hash=hash_ai_config(ai_cfg),
    )
    db.add(pipeline)
    await db.flush()
    return await _pipeline_for_api_response(db, pipeline.id)


async def get_pipeline(
    db: AsyncSession, pipeline_id: UUID, company_id: UUID
) -> Pipeline:
    result = await db.execute(
        select(Pipeline)
        .options(
            selectinload(Pipeline.camera).selectinload(Camera.location),
            selectinload(Pipeline.ai_model),
        )
        .where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()
    if pipeline is None:
        raise NotFoundException(detail="Pipeline not found")
    if pipeline.company_id != company_id:
        raise ForbiddenException(detail="Pipeline does not belong to your company")
    return pipeline


async def list_pipelines(
    db: AsyncSession,
    company_id: UUID,
    skip: int = 0,
    limit: int | None = None,
    q: str | None = None,
    status: str | None = None,
    camera_id: UUID | None = None,
    location_id: UUID | None = None,
    has_roi: bool | None = None,
    has_schedule: bool | None = None,
    sort_by: str | None = None,
    sort_dir: str | None = None,
) -> tuple[list[Pipeline], int]:
    """คืน (items, total) — ถ้าไม่ส่ง limit จะคืน records ทั้งหมด.

    *status*: ``running`` | ``stopped`` | ``error`` (หรือไม่ส่ง = ทั้งหมด)
    *sort_by*: whitelist — ``created_at``, ``camera_name``, ``status``, ``model_name``, ``stream_url``, ``name``
    """
    from sqlalchemy import and_, desc, or_
    from sqlalchemy import func as sa_func

    conds = [Pipeline.company_id == company_id]
    if camera_id is not None:
        conds.append(Pipeline.camera_id == camera_id)
    if location_id is not None:
        conds.append(Camera.location_id == location_id)
    if q:
        q_lower = q.lower()
        conds.append(
            or_(
                sa_func.lower(Camera.name).contains(q_lower),
                sa_func.lower(AIModel.name).contains(q_lower),
                sa_func.lower(Pipeline.name).contains(q_lower),
            )
        )
    if status == "running":
        conds.append(Pipeline.status == "running")
    elif status == "error":
        conds.append(Pipeline.status == "error")
    elif status == "stopped":
        conds.append(Pipeline.status == "stopped")

    if has_roi is True:
        conds.append(
            or_(
                Pipeline.ai_config["roi_rect"].isnot(None),
                Pipeline.ai_config["roi_polygon"].isnot(None),
            )
        )
    elif has_roi is False:
        conds.append(
            and_(
                or_(
                    Pipeline.ai_config.is_(None),
                    Pipeline.ai_config["roi_rect"].is_(None),
                ),
                or_(
                    Pipeline.ai_config.is_(None),
                    Pipeline.ai_config["roi_polygon"].is_(None),
                ),
            )
        )

    if has_schedule is True:
        conds.append(Pipeline.ai_config["schedule"].isnot(None))
    elif has_schedule is False:
        conds.append(
            or_(Pipeline.ai_config.is_(None), Pipeline.ai_config["schedule"].is_(None))
        )

    final_where = and_(*conds) if len(conds) > 1 else conds[0]

    count_q = (
        select(sa_func.count())
        .select_from(Pipeline)
        .join(Camera, Pipeline.camera_id == Camera.id)
        .join(AIModel, Pipeline.model_id == AIModel.id)
        .where(final_where)
    )
    total = (await db.execute(count_q)).scalar_one()

    sort_key = (sort_by or "").strip().lower()
    direction_desc = (sort_dir or "").strip().lower() == "desc"
    sort_column = {
        "created_at": Pipeline.created_at,
        "camera_name": Camera.name,
        "name": Pipeline.name,
        "status": Pipeline.status,
        "model_name": AIModel.name,
        "stream_url": Camera.stream_url,
    }.get(sort_key)

    if sort_column is None:
        order_exprs = (desc(Pipeline.created_at), desc(Pipeline.id))
    else:
        primary = sort_column.desc() if direction_desc else sort_column.asc()
        order_exprs = (primary, desc(Pipeline.id))

    query = (
        select(Pipeline)
        .options(
            selectinload(Pipeline.ai_model),
            selectinload(Pipeline.camera).selectinload(Camera.location),
        )
        .join(Camera, Pipeline.camera_id == Camera.id)
        .join(AIModel, Pipeline.model_id == AIModel.id)
        .where(final_where)
        .order_by(*order_exprs)
        .offset(skip)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def pipeline_list_status_summary(
    db: AsyncSession,
    company_id: UUID,
    q: str | None = None,
    camera_id: UUID | None = None,
    location_id: UUID | None = None,
    has_roi: bool | None = None,
    has_schedule: bool | None = None,
) -> dict[str, int]:
    """Counts by status for list header chips — same base filters as ``list_pipelines`` minus ``status``."""
    from sqlalchemy import and_, case, or_
    from sqlalchemy import func as sa_func

    conds = [Pipeline.company_id == company_id]
    if camera_id is not None:
        conds.append(Pipeline.camera_id == camera_id)
    if location_id is not None:
        conds.append(Camera.location_id == location_id)
    if q:
        q_lower = q.lower()
        conds.append(
            or_(
                sa_func.lower(Camera.name).contains(q_lower),
                sa_func.lower(AIModel.name).contains(q_lower),
                sa_func.lower(Pipeline.name).contains(q_lower),
            )
        )

    if has_roi is True:
        conds.append(
            or_(
                Pipeline.ai_config["roi_rect"].isnot(None),
                Pipeline.ai_config["roi_polygon"].isnot(None),
            )
        )
    elif has_roi is False:
        conds.append(
            and_(
                or_(
                    Pipeline.ai_config.is_(None),
                    Pipeline.ai_config["roi_rect"].is_(None),
                ),
                or_(
                    Pipeline.ai_config.is_(None),
                    Pipeline.ai_config["roi_polygon"].is_(None),
                ),
            )
        )

    if has_schedule is True:
        conds.append(Pipeline.ai_config["schedule"].isnot(None))
    elif has_schedule is False:
        conds.append(
            or_(Pipeline.ai_config.is_(None), Pipeline.ai_config["schedule"].is_(None))
        )
    final_where = and_(*conds) if len(conds) > 1 else conds[0]

    row = (
        await db.execute(
            select(
                sa_func.sum(case((Pipeline.status == "running", 1), else_=0)).label(
                    "running"
                ),
                sa_func.sum(case((Pipeline.status == "stopped", 1), else_=0)).label(
                    "stopped"
                ),
                sa_func.sum(case((Pipeline.status == "error", 1), else_=0)).label(
                    "error"
                ),
                sa_func.count().label("total"),
            )
            .select_from(Pipeline)
            .join(Camera, Pipeline.camera_id == Camera.id)
            .join(AIModel, Pipeline.model_id == AIModel.id)
            .where(final_where)
        )
    ).one()

    return {
        "running": int(row.running or 0),
        "stopped": int(row.stopped or 0),
        "error": int(row.error or 0),
        "total": int(row.total or 0),
    }


async def update_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    data: PipelineUpdate,
    company_id: UUID,
    redis_service: RedisService | None = None,
) -> Pipeline:
    pipeline = await get_pipeline(db, pipeline_id, company_id)
    old_bbox_overlay = bool((pipeline.ai_config or {}).get("bbox_overlay"))
    was_running = pipeline.status == "running"
    update_data = data.model_dump(exclude_unset=True)
    if "ai_config" in update_data:
        validate_pipeline_ai_config(update_data["ai_config"])
        pipeline.config_hash = hash_ai_config(update_data["ai_config"])
    for field, value in update_data.items():
        setattr(pipeline, field, value)
    await db.flush()
    new_bbox_overlay = bool((pipeline.ai_config or {}).get("bbox_overlay"))
    if (
        redis_service is not None
        and was_running
        and old_bbox_overlay != new_bbox_overlay
    ):
        await stop_pipeline(db, pipeline_id, company_id, redis_service)
        await start_pipeline(db, pipeline_id, company_id, redis_service)
    return await _pipeline_for_api_response(db, pipeline.id)


async def build_pipeline_start_payload(db: AsyncSession, pipeline: Pipeline) -> dict:
    """Worker "start" task payload for a pipeline (camera + ai_model must be
    loaded). Single source of truth — used by :func:`start_pipeline` and the
    auto-resume monitor so a resumed pipeline runs the exact same config."""
    company_id_uuid = pipeline.company_id
    ai_config = dict(pipeline.ai_config or {})
    ai_config["bbox_overlay"] = True
    if "face_threshold" not in ai_config:
        co_settings = await setting_service.get_settings(db, company_id_uuid)
        defaults = co_settings.ai_default_config or {}
        if isinstance(defaults.get("face_threshold"), (int, float)):
            ai_config["face_threshold"] = float(defaults["face_threshold"])
    if ai_config.get("target_fps") is None:
        ai_config["target_fps"] = 12
    if ai_config.get("ai_fps") is None:
        ai_config["ai_fps"] = 6

    effective_stream_url = await stream_credential_service.resolve_effective_stream_url(
        db, pipeline.camera
    )

    return {
        "action": "start",
        "pipeline_id": str(pipeline.id),
        "company_id": str(company_id_uuid),
        "camera_id": str(pipeline.camera_id),
        "camera_stream_url": effective_stream_url,
        "camera_protocol": pipeline.camera.protocol,
        "model_type": pipeline.ai_model.model_type,
        "model_path": pipeline.ai_model.file_path,
        "ai_config": ai_config,
    }


async def start_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    redis_service: RedisService,
    *,
    user: User | None = None,
) -> Pipeline:
    pipeline = await get_pipeline(db, pipeline_id, company_id)

    if not pipeline.camera.is_active:
        raise BadRequestException(
            detail="Camera is disabled — enable the camera before starting a pipeline"
        )

    if pipeline.status in ("running", "starting"):
        raise BadRequestException(detail="Pipeline is already running")
    if pipeline.status == "stopping":
        raise BadRequestException(
            detail="Pipeline is still stopping — wait and try again"
        )

    await company_quota_service.assert_can_start_pipeline(db, company_id)

    company_id_uuid = pipeline.company_id
    task_payload = await build_pipeline_start_payload(db, pipeline)
    ai_config = task_payload["ai_config"]
    await redis_service.enqueue_task(json.dumps(task_payload))

    now = datetime.now(UTC)
    version_id = await resolve_current_ai_model_version_id(db, pipeline.model_id)
    # Worker confirms ``running`` after the first frame; until then UI polls health.
    pipeline.status = "starting"
    pipeline.is_active = True
    pipeline.last_started_at = now
    pipeline.last_error_message = None
    pipeline.last_error_at = None
    pipeline.started_by_user_id = user.id if user is not None else None
    pipeline.active_ai_model_version_id = version_id
    pipeline.config_hash = hash_ai_config(ai_config)
    await append_pipeline_run_log(
        db,
        pipeline_id=pipeline.id,
        company_id=company_id_uuid,
        action="start",
        status="starting",
        user_id=user.id if user is not None else None,
        ai_model_version_id=version_id,
    )
    await db.flush()

    # Publish PIPELINE_STARTING → WS กรองตาม company_id ต้องมีฟิลด์นี้เสมอ
    event_msg = json.dumps(
        {
            "event_type": "PIPELINE_STARTING",
            "pipeline_id": str(pipeline.id),
            "company_id": str(company_id_uuid),
            "status": "starting",
        }
    )
    await redis_service.publish_event(event_msg)

    return await _pipeline_for_api_response(db, pipeline.id)


async def stop_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    redis_service: RedisService,
    *,
    user: User | None = None,
) -> Pipeline:
    pipeline = await get_pipeline(db, pipeline_id, company_id)

    if pipeline.status in ("stopped", "stopping"):
        raise BadRequestException(detail="Pipeline is already stopped")

    task_payload = {
        "action": "stop",
        "pipeline_id": str(pipeline.id),
    }
    await redis_service.enqueue_task(json.dumps(task_payload))

    now = datetime.now(UTC)
    # Worker confirms ``stopped`` in the runner finally block.
    pipeline.status = "stopping"
    pipeline.is_active = False
    pipeline.last_stopped_at = now
    await append_pipeline_run_log(
        db,
        pipeline_id=pipeline.id,
        company_id=pipeline.company_id,
        action="stop",
        status="stopping",
        user_id=user.id if user is not None else None,
    )
    await db.flush()

    event_msg = json.dumps(
        {
            "event_type": "PIPELINE_STOPPING",
            "pipeline_id": str(pipeline.id),
            "company_id": str(pipeline.camera.company_id),
            "status": "stopping",
        }
    )
    await redis_service.publish_event(event_msg)

    return await _pipeline_for_api_response(db, pipeline.id)


async def delete_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    redis_service: RedisService,
) -> None:
    """ลบ pipeline — ถ้ากำลัง running จะส่งคำสั่ง stop ให้ Worker ก่อนแล้วจึงลบ."""
    pipeline = await get_pipeline(db, pipeline_id, company_id)

    if pipeline.status in ("running", "starting", "stopping"):
        # หยุด Worker ก่อนเสมอ เพื่อไม่ให้ Worker หลุดค้าง
        stop_payload = {
            "action": "stop",
            "pipeline_id": str(pipeline.id),
        }
        await redis_service.enqueue_task(json.dumps(stop_payload))

    await db.delete(pipeline)
    await db.flush()


def _bulk_error_message(pipeline_id: UUID, exc: BaseException) -> str:
    detail = getattr(exc, "detail", None)
    if detail is None:
        return f"{pipeline_id}: {exc}"
    if isinstance(detail, list):
        detail = detail[0] if detail else str(exc)
    return f"{pipeline_id}: {detail}"


async def duplicate_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    user: User,
    company_id: UUID,
) -> Pipeline:
    """Clone camera, model, and ai_config into a new stopped pipeline."""
    source = await get_pipeline(db, pipeline_id, company_id)
    ai_cfg = copy.deepcopy(source.ai_config) if source.ai_config else None
    dup_name = source.name or source.display_name
    if dup_name:
        dup_name = f"{dup_name} (copy)"
    data = PipelineCreate(
        camera_id=source.camera_id,
        model_id=source.model_id,
        name=dup_name,
        ai_config=ai_cfg,
    )
    return await create_pipeline(db, data, user)


async def bulk_start_pipelines(
    db: AsyncSession,
    pipeline_ids: list[UUID],
    company_id: UUID,
    redis_service: RedisService,
    *,
    user: User | None = None,
) -> tuple[int, int, list[str]]:
    ok = failed = 0
    errors: list[str] = []
    for pid in pipeline_ids:
        try:
            await start_pipeline(db, pid, company_id, redis_service, user=user)
            ok += 1
        except AppException as exc:
            failed += 1
            errors.append(_bulk_error_message(pid, exc))
    return ok, failed, errors


async def bulk_stop_pipelines(
    db: AsyncSession,
    pipeline_ids: list[UUID],
    company_id: UUID,
    redis_service: RedisService,
    *,
    user: User | None = None,
) -> tuple[int, int, list[str]]:
    ok = failed = 0
    errors: list[str] = []
    for pid in pipeline_ids:
        try:
            await stop_pipeline(db, pid, company_id, redis_service, user=user)
            ok += 1
        except AppException as exc:
            failed += 1
            errors.append(_bulk_error_message(pid, exc))
    return ok, failed, errors


async def list_pipeline_run_log(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    *,
    limit: int = 50,
) -> list[PipelineRunLog]:
    await get_pipeline(db, pipeline_id, company_id)
    cap = min(max(limit, 1), 200)
    result = await db.execute(
        select(PipelineRunLog)
        .where(
            PipelineRunLog.pipeline_id == pipeline_id,
            PipelineRunLog.company_id == company_id,
        )
        .order_by(PipelineRunLog.created_at.desc())
        .limit(cap)
    )
    return list(result.scalars().all())


async def bulk_delete_pipelines(
    db: AsyncSession,
    pipeline_ids: list[UUID],
    company_id: UUID,
    redis_service: RedisService,
) -> tuple[int, int, list[str]]:
    ok = failed = 0
    errors: list[str] = []
    for pid in pipeline_ids:
        try:
            await delete_pipeline(db, pid, company_id, redis_service)
            ok += 1
        except AppException as exc:
            failed += 1
            errors.append(_bulk_error_message(pid, exc))
    return ok, failed, errors
