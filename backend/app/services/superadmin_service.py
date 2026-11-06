import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
)
from app.models.event import Event
from app.models.setting import CompanySetting
from app.models.tenant import Company
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelSuperadminListItem,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionsResponse,
    CompanyCreate,
    CompanyUpdate,
    CompanyUsageStatsResponse,
)
from app.utils.model_files import (
    MODEL_WEIGHT_SUFFIXES,
    get_models_store_dir,
    is_ai_model_visible_in_ui,
)


async def create_company(db: AsyncSession, data: CompanyCreate) -> Company:
    existing = await db.execute(select(Company).where(Company.slug == data.slug))
    if existing.scalar_one_or_none():
        raise ConflictException(
            detail=f"Company with slug '{data.slug}' already exists"
        )

    company = Company(
        name=data.name,
        slug=data.slug,
        description=data.description,
        plan_tier=data.plan_tier,
        max_cameras=data.max_cameras,
    )
    for field, value in data.model_dump(
        exclude={"name", "slug", "description", "plan_tier", "max_cameras"},
        exclude_unset=True,
    ).items():
        setattr(company, field, value)
    db.add(company)
    await db.flush()

    settings = CompanySetting(company_id=company.id)
    db.add(settings)
    await db.flush()

    from app.services import rbac_service, tenant_provision_service

    await rbac_service.ensure_system_roles(db, company.id)
    await tenant_provision_service.provision_starter_models(db, company.id)

    await db.refresh(company)
    return company


async def get_company(db: AsyncSession, company_id: UUID) -> Company:
    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if company is None:
        raise NotFoundException(detail="Company not found")
    return company


async def get_company_usage_stats(
    db: AsyncSession, company_id: UUID
) -> CompanyUsageStatsResponse:
    await get_company(db, company_id)
    cam_row = await db.execute(
        select(func.count()).select_from(Camera).where(Camera.company_id == company_id)
    )
    camera_count = int(cam_row.scalar_one() or 0)
    pipe_row = await db.execute(
        select(func.count())
        .select_from(Pipeline)
        .join(Camera, Camera.id == Pipeline.camera_id)
        .where(Camera.company_id == company_id)
    )
    pipeline_count = int(pipe_row.scalar_one() or 0)
    since = datetime.now(UTC) - timedelta(days=30)
    ev_row = await db.execute(
        select(func.count())
        .select_from(Event)
        .where(Event.company_id == company_id, Event.created_at >= since)
    )
    events_last_30d = int(ev_row.scalar_one() or 0)
    return CompanyUsageStatsResponse(
        company_id=company_id,
        camera_count=camera_count,
        pipeline_count=pipeline_count,
        events_last_30d=events_last_30d,
    )


async def list_companies(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    is_active: bool | None = None,
) -> tuple[list[Company], int]:
    query = select(Company)
    count_query = select(func.count()).select_from(Company)

    if is_active is not None:
        query = query.where(Company.is_active == is_active)
        count_query = count_query.where(Company.is_active == is_active)

    count_result = await db.execute(count_query)
    total = count_result.scalar_one()

    result = await db.execute(
        query.order_by(Company.created_at.desc()).offset(skip).limit(limit)
    )
    companies = list(result.scalars().all())
    return companies, total


async def update_company(
    db: AsyncSession, company_id: UUID, data: CompanyUpdate
) -> Company:
    company = await get_company(db, company_id)
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(company, field, value)
    await db.flush()
    await db.refresh(company)
    return company


async def create_global_ai_model(
    db: AsyncSession, data: AIModelCreate
) -> list[AIModel]:
    """สร้าง 1 แถว (ระบุ ``company_id``) หรือหลายแถว — 1 รายต่อ 1 บริษัท เมื่อ ``company_id`` ไม่ระบุ."""
    if data.company_id is not None:
        m = AIModel(
            company_id=data.company_id,
            name=data.name,
            model_type=data.model_type,
            file_path=data.file_path,
            version=data.version,
            config=data.config,
            algorithm_code=data.algorithm_code,
        )
        db.add(m)
        await db.flush()
        await db.refresh(m)
        return [m]

    result = await db.execute(select(Company).order_by(Company.name))
    companies = list(result.scalars().all())
    if not companies:
        raise BadRequestException(
            detail="No companies in database. Create a company or pass company_id.",
        )
    out: list[AIModel] = []
    for c in companies:
        m = AIModel(
            company_id=c.id,
            name=data.name,
            model_type=data.model_type,
            file_path=data.file_path,
            version=data.version,
            config=data.config,
            algorithm_code=data.algorithm_code,
        )
        db.add(m)
        out.append(m)
    await db.flush()
    for m in out:
        await db.refresh(m)
    return out


async def list_all_ai_models(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
) -> list[AIModelSuperadminListItem]:
    result = await db.execute(
        select(AIModel, Company.name.label("company_name"))
        .outerjoin(Company, AIModel.company_id == Company.id)
        .order_by(AIModel.created_at.desc())
    )
    all_visible = [
        (m, company_name)
        for m, company_name in result.all()
        if is_ai_model_visible_in_ui(m.model_type, m.file_path)
    ]
    items = []
    for model, company_name in all_visible[skip : skip + limit]:
        item = AIModelSuperadminListItem.model_validate(model)
        item.company_name = company_name
        items.append(item)
    return items


async def update_global_ai_model(
    db: AsyncSession,
    model_id: UUID,
    data: AIModelUpdate,
    user_id: UUID | None = None,
) -> AIModel:
    from app.services.ai_model_versioning import (
        append_previous_file_path_on_change,
        record_version_row,
    )

    result = await db.execute(select(AIModel).where(AIModel.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundException(detail="AI Model not found")

    update_data = data.model_dump(exclude_unset=True)
    new_path = update_data.get("file_path")
    append_previous_file_path_on_change(model, new_path, changed_by_user_id=user_id)
    for field, value in update_data.items():
        setattr(model, field, value)
    await db.flush()
    if new_path:
        # Phase 3.7 — mirror the file_path change into the new versions table.
        await record_version_row(
            db,
            ai_model=model,
            file_path=str(new_path),
            source="upload",
            created_by_user_id=user_id,
        )
    await db.refresh(model)
    return model


_SAFE_WEIGHT_NAME = re.compile(r"[^a-zA-Z0-9._\-]+")


def _safe_weight_filename(name: str) -> str:
    base = Path(name or "").name or "weight.pt"
    stem = _SAFE_WEIGHT_NAME.sub("_", Path(base).stem).strip("._") or "weight"
    suf = Path(base).suffix.lower()
    out = f"{stem}{suf}"
    return out[:200]


async def get_global_ai_model(db: AsyncSession, model_id: UUID) -> AIModel:
    result = await db.execute(select(AIModel).where(AIModel.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundException(detail="AI Model not found")
    return model


async def get_global_ai_model_versions(
    db: AsyncSession, model_id: UUID
) -> AIModelVersionsResponse:
    from app.schemas.vision_schema import AIModelVersionEntry
    from app.services.ai_model_versioning import (
        _normalize_entry,
        check_file_exists,
        file_sha256,
        file_size_bytes,
    )

    model = await get_global_ai_model(db, model_id)
    cfg = model.config if isinstance(model.config, dict) else {}
    raw = cfg.get("previous_file_paths")

    prev_flat: list[str] = []
    entries: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            normed = _normalize_entry(item)
            if normed:
                prev_flat.append(normed["path"])
                entries.append(normed)

    version_list: list[AIModelVersionEntry] = []
    for e in entries:
        version_list.append(
            AIModelVersionEntry(
                path=e["path"],
                changed_at=e.get("changed_at"),
                changed_by=e.get("changed_by"),
                label=e.get("label"),
                file_exists=check_file_exists(e["path"]),
                file_size_bytes=file_size_bytes(e["path"]),
                file_sha256=file_sha256(e["path"]),
            )
        )

    return AIModelVersionsResponse(
        model_id=model.id,
        current_file_path=model.file_path,
        current_file_exists=check_file_exists(model.file_path),
        current_file_size_bytes=file_size_bytes(model.file_path),
        current_file_sha256=file_sha256(model.file_path),
        previous_file_paths=prev_flat,
        versions=version_list,
    )


async def upload_global_model_weight(
    file_bytes: bytes,
    original_filename: str | None,
) -> AIModelUploadWeightResponse:
    safe = _safe_weight_filename(original_filename or "weight.pt")
    suf = Path(safe).suffix.lower()
    if not suf or suf not in MODEL_WEIGHT_SUFFIXES:
        raise BadRequestException(
            detail=f"Unsupported or missing file extension; allowed: {sorted(MODEL_WEIGHT_SUFFIXES)}",
        )
    store = get_models_store_dir()
    store.mkdir(parents=True, exist_ok=True)
    key = f"{uuid.uuid4().hex[:12]}_{safe}"
    dest = store / key
    dest.write_bytes(file_bytes)
    # Phase 3.7 — best-effort ``torch.load`` smoke test for ``.pt``/``.pth`` files.
    from app.services.ai_model_versioning import validate_weight_file

    if not validate_weight_file(str(dest)):
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
        raise BadRequestException(
            detail="Uploaded weight file failed torch.load validation",
        )
    fp = f"/app/models_store/{key}"
    return AIModelUploadWeightResponse(file_path=fp, original_filename=safe)


async def clone_pipelines_from_template(
    db: AsyncSession, target_company_id: UUID, template_company_id: UUID
) -> int:
    """Clone all cameras and pipelines from a template company to a target company."""
    # Ensure both companies exist
    await get_company(db, target_company_id)
    await get_company(db, template_company_id)

    # 1. Clone Cameras
    stmt_cameras = select(Camera).where(Camera.company_id == template_company_id)
    template_cameras = (await db.execute(stmt_cameras)).scalars().all()

    camera_map = {}
    for cam in template_cameras:
        new_cam = Camera(
            company_id=target_company_id,
            name=f"{cam.name} (Clone)",
            stream_url=cam.stream_url,
            protocol=cam.protocol,
            description=cam.description,
            is_active=False,  # Draft/Disabled by default
            connectivity_status="unknown",
        )
        db.add(new_cam)
        await db.flush()
        camera_map[cam.id] = new_cam.id

    # 2. Get all pipelines from template
    stmt = select(Pipeline).where(Pipeline.company_id == template_company_id)
    result = await db.execute(stmt)
    template_pipelines = result.scalars().all()

    if not template_pipelines:
        return 0

    # 3. Get all AIModels from target company to map model_id
    stmt_target_models = select(AIModel).where(AIModel.company_id == target_company_id)
    target_models_result = await db.execute(stmt_target_models)
    target_models = target_models_result.scalars().all()
    target_models_by_path = {m.file_path: m for m in target_models if m.file_path}

    # 4. Get all AIModels from template company
    stmt_template_models = select(AIModel).where(
        AIModel.company_id == template_company_id
    )
    template_models_result = await db.execute(stmt_template_models)
    template_models = template_models_result.scalars().all()
    template_models_by_id = {m.id: m for m in template_models}

    cloned_count = 0
    for p in template_pipelines:
        # Find matching model in target
        target_model_id = None
        tpl_model = template_models_by_id.get(p.model_id)
        if tpl_model and tpl_model.file_path:
            matched = target_models_by_path.get(tpl_model.file_path)
            if matched:
                target_model_id = matched.id

        if not target_model_id:
            raise BadRequestException(
                f"Cannot clone pipeline '{p.name}': Target company is missing AI Model with path '{tpl_model.file_path if tpl_model else 'unknown'}'"
            )

        # Clone pipeline (only fields that exist on the Pipeline model)
        new_p = Pipeline(
            name=f"{p.name} (Clone)",
            company_id=target_company_id,
            camera_id=camera_map.get(p.camera_id),  # Mapped camera
            model_id=target_model_id,
            ai_config=p.ai_config,
            status="draft",
        )
        db.add(new_p)
        cloned_count += 1

    await db.commit()
    return cloned_count
