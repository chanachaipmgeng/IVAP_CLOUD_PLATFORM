import copy
import json
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    AppException,
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.vision_schema import PipelineCreate, PipelineUpdate
from app.services import setting_service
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
    cam_result = await db.execute(
        select(Camera).where(Camera.id == data.camera_id)
    )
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
    if model_result.scalar_one_or_none() is None:
        raise NotFoundException(detail="AI Model not found")

    validate_pipeline_ai_config(data.ai_config)

    pipeline = Pipeline(
        camera_id=data.camera_id,
        model_id=data.model_id,
        ai_config=data.ai_config,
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
    if pipeline.camera.company_id != company_id:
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
    sort_by: str | None = None,
    sort_dir: str | None = None,
) -> tuple[list[Pipeline], int]:
    """คืน (items, total) — ถ้าไม่ส่ง limit จะคืน records ทั้งหมด.

    *status*: ``running`` | ``stopped`` | ``error`` (หรือไม่ส่ง = ทั้งหมด)
    *sort_by*: whitelist — ``created_at``, ``camera_name``, ``status``, ``model_name``, ``stream_url``
    """
    from sqlalchemy import and_, desc, func as sa_func, or_

    conds = [Camera.company_id == company_id]
    if camera_id is not None:
        conds.append(Pipeline.camera_id == camera_id)
    if q:
        q_lower = q.lower()
        conds.append(
            or_(
                sa_func.lower(Camera.name).contains(q_lower),
                sa_func.lower(AIModel.name).contains(q_lower),
            )
        )
    if status == "running":
        conds.append(Pipeline.status == "running")
    elif status == "error":
        conds.append(Pipeline.status == "error")
    elif status == "stopped":
        conds.append(Pipeline.status == "stopped")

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
) -> dict[str, int]:
    """Counts by status for list header chips — same base filters as ``list_pipelines`` minus ``status``."""
    from sqlalchemy import and_, case, func as sa_func, or_

    conds = [Camera.company_id == company_id]
    if camera_id is not None:
        conds.append(Pipeline.camera_id == camera_id)
    if q:
        q_lower = q.lower()
        conds.append(
            or_(
                sa_func.lower(Camera.name).contains(q_lower),
                sa_func.lower(AIModel.name).contains(q_lower),
            )
        )
    final_where = and_(*conds) if len(conds) > 1 else conds[0]

    row = (
        await db.execute(
            select(
                sa_func.sum(case((Pipeline.status == "running", 1), else_=0)).label("running"),
                sa_func.sum(case((Pipeline.status == "stopped", 1), else_=0)).label("stopped"),
                sa_func.sum(case((Pipeline.status == "error", 1), else_=0)).label("error"),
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


async def start_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    redis_service: RedisService,
) -> Pipeline:
    pipeline = await get_pipeline(db, pipeline_id, company_id)

    if not pipeline.camera.is_active:
        raise BadRequestException(
            detail="Camera is disabled — enable the camera before starting a pipeline"
        )

    if pipeline.status == "running":
        raise BadRequestException(detail="Pipeline is already running")

    count_result = await db.execute(
        select(func.count()).select_from(Pipeline).where(Pipeline.status == "running")
    )
    active_count = count_result.scalar() or 0
    max_concurrent = 10
    if active_count >= max_concurrent:
        raise BadRequestException(
            detail=f"Resource limit reached: {active_count}/{max_concurrent} pipelines running. "
            "Stop an existing pipeline or scale workers."
        )

    company_id_uuid = pipeline.camera.company_id
    ai_config = dict(pipeline.ai_config or {})
    # Match pipeline dialog default (opt-out): stream clean JPEG + client overlay unless explicitly off.
    if ai_config.get("bbox_overlay") is not False:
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

    task_payload = {
        "action": "start",
        "pipeline_id": str(pipeline.id),
        "company_id": str(company_id_uuid),
        "camera_id": str(pipeline.camera_id),
        "camera_stream_url": pipeline.camera.stream_url,
        "camera_protocol": pipeline.camera.protocol,
        "model_type": pipeline.ai_model.model_type,
        "model_path": pipeline.ai_model.file_path,
        "ai_config": ai_config,
    }
    await redis_service.enqueue_task(json.dumps(task_payload))

    pipeline.status = "running"
    pipeline.is_active = True
    await db.flush()

    # Publish PIPELINE_STARTED → WS กรองตาม company_id ต้องมีฟิลด์นี้เสมอ
    event_msg = json.dumps({
        "event_type": "PIPELINE_STARTED",
        "pipeline_id": str(pipeline.id),
        "company_id": str(company_id_uuid),
        "status": "running",
    })
    await redis_service.publish_event(event_msg)

    return await _pipeline_for_api_response(db, pipeline.id)


async def stop_pipeline(
    db: AsyncSession,
    pipeline_id: UUID,
    company_id: UUID,
    redis_service: RedisService,
) -> Pipeline:
    pipeline = await get_pipeline(db, pipeline_id, company_id)

    if pipeline.status == "stopped":
        raise BadRequestException(detail="Pipeline is already stopped")

    task_payload = {
        "action": "stop",
        "pipeline_id": str(pipeline.id),
    }
    await redis_service.enqueue_task(json.dumps(task_payload))

    pipeline.status = "stopped"
    pipeline.is_active = False
    await db.flush()

    event_msg = json.dumps({
        "event_type": "PIPELINE_STOPPED",
        "pipeline_id": str(pipeline.id),
        "company_id": str(pipeline.camera.company_id),
        "status": "stopped",
    })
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

    if pipeline.status == "running":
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
    data = PipelineCreate(
        camera_id=source.camera_id,
        model_id=source.model_id,
        ai_config=ai_cfg,
    )
    return await create_pipeline(db, data, user)


async def bulk_start_pipelines(
    db: AsyncSession,
    pipeline_ids: list[UUID],
    company_id: UUID,
    redis_service: RedisService,
) -> tuple[int, int, list[str]]:
    ok = failed = 0
    errors: list[str] = []
    for pid in pipeline_ids:
        try:
            await start_pipeline(db, pid, company_id, redis_service)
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
) -> tuple[int, int, list[str]]:
    ok = failed = 0
    errors: list[str] = []
    for pid in pipeline_ids:
        try:
            await stop_pipeline(db, pid, company_id, redis_service)
            ok += 1
        except AppException as exc:
            failed += 1
            errors.append(_bulk_error_message(pid, exc))
    return ok, failed, errors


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
