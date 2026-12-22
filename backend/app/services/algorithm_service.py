from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.core.platform_models import YOLOV8N_PATH
from app.models.algorithm import AlgorithmDefinition
from app.models.vision import AIModel
from app.schemas.algorithm_schema import (
    AlgorithmCreate,
    AlgorithmResponse,
    AlgorithmUpdate,
)
from app.utils.model_files import ai_model_file_exists, is_face_like_model_type

# Used when the API process cannot import the worker plug-in registry.
_FALLBACK_CUSTOM_LOGIC = frozenset(
    {
        "line_crossing",
        "loitering",
        "dwell_time",
        "crowd_count_zone",
        "people_counting",
        "smoking_identity",
        "absence_from_post",
        "prolonged_stillness",
        "escalator_reverse",
        "people_count_change",
        "left_object",
        "abnormal_video",
        "camera_movement",
        "warehouse_collision",
        "human_vehicle_anticollision",
        "ship_crossing_line",
        "ship_deviation",
        "text_recognition",
    }
)


def custom_logic_plugin_codes() -> frozenset[str]:
    codes = set(_FALLBACK_CUSTOM_LOGIC)
    try:
        from worker.custom_logic import list_handlers

        codes.update(sig.code for sig in list_handlers())
    except Exception:
        pass
    return frozenset(codes)


# YOLO algorithms that need no weight of their own: the base person/vehicle/animal/boat
# model (COCO classes) already detects their target, and the pipeline zone does the rest.
_BASE_DETECTOR_ALGORITHMS = frozenset(
    {
        "area_vehicle_counting",
        "crane_load_intrusion",
        "crowd_density",
        "crowd_gathering",
        "fence_crossing",
        "illegal_parking",
        "livestock_intrusion",
        "luggage_detection",
        "non_motor_parking",
        "parking_space",
        "pedestrian_intrusion",
        "road_objects",
        "ship_count",
        "ship_traffic",
        "training_gathering",
        "vehicle_intrusion",
    }
)


@dataclass(frozen=True)
class AvailableWeights:
    """Weights that exist on disk for the caller's active models."""

    algorithm_codes: frozenset[str]
    base_detector: bool


async def available_weights(
    db: AsyncSession, company_id: UUID | None
) -> AvailableWeights:
    """Weights usable by ``company_id``. ``None`` (superadmin) looks at every company."""
    query = select(AIModel).where(AIModel.is_active.is_(True))
    if company_id is not None:
        query = query.where(AIModel.company_id == company_id)

    codes: set[str] = set()
    base_detector = False
    base_file = Path(YOLOV8N_PATH).name
    for model in (await db.execute(query)).scalars():
        if not ai_model_file_exists(model.file_path):
            continue
        config = model.config if isinstance(model.config, dict) else {}
        code = model.algorithm_code or config.get("algorithm_code")
        if isinstance(code, str) and code:
            codes.add(code)
        file_name = str(model.file_path).replace("\\", "/").rsplit("/", 1)[-1]
        if file_name == base_file or config.get("cascade_role") == "person_detection":
            base_detector = True
    return AvailableWeights(frozenset(codes), base_detector)


def algorithm_runtime_ready(
    model_type: str, code: str, weights: AvailableWeights
) -> bool:
    kind = (model_type or "").strip()
    if kind == "custom_logic":
        return code in custom_logic_plugin_codes()
    if is_face_like_model_type(kind):
        # InsightFace downloads its own bundle; there is no weight file to look for.
        return True
    if code in weights.algorithm_codes:
        return True
    return weights.base_detector and code in _BASE_DETECTOR_ALGORITHMS


def _plugin_config_schema(code: str) -> dict | None:
    try:
        from worker.custom_logic import CUSTOM_LOGIC_REGISTRY

        entry = CUSTOM_LOGIC_REGISTRY.get(code)
        if entry is not None and entry[1].config_schema:
            return entry[1].config_schema
    except Exception:
        return None
    return None


def algorithm_to_response(
    row: AlgorithmDefinition, weights: AvailableWeights
) -> AlgorithmResponse:
    data = AlgorithmResponse.model_validate(row)
    updates: dict = {
        "runtime_ready": algorithm_runtime_ready(row.model_type, row.code, weights)
    }
    schema = _plugin_config_schema(row.code)
    if schema:
        updates["config_schema"] = schema
    return data.model_copy(update=updates)


async def list_algorithms(
    db: AsyncSession,
    category: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> list[AlgorithmDefinition]:
    query = select(AlgorithmDefinition)

    if category:
        query = query.where(AlgorithmDefinition.category == category)
    if is_active is not None:
        query = query.where(AlgorithmDefinition.is_active == is_active)
    if search:
        query = query.where(
            AlgorithmDefinition.name.ilike(f"%{search}%")
            | AlgorithmDefinition.code.ilike(f"%{search}%")
            | AlgorithmDefinition.description.ilike(f"%{search}%")
        )

    query = query.order_by(AlgorithmDefinition.category, AlgorithmDefinition.name)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_algorithm(db: AsyncSession, code: str) -> AlgorithmDefinition:
    result = await db.execute(
        select(AlgorithmDefinition).where(AlgorithmDefinition.code == code)
    )
    algo = result.scalar_one_or_none()
    if algo is None:
        raise NotFoundException(detail=f"Algorithm '{code}' not found")
    return algo


async def list_categories(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(
            AlgorithmDefinition.category,
            func.count(AlgorithmDefinition.id),
        )
        .where(AlgorithmDefinition.is_active.is_(True))
        .group_by(AlgorithmDefinition.category)
        .order_by(AlgorithmDefinition.category)
    )
    return [{"category": row[0], "count": row[1]} for row in result.fetchall()]


async def create_algorithm(
    db: AsyncSession, data: AlgorithmCreate
) -> AlgorithmDefinition:
    existing = await db.execute(
        select(AlgorithmDefinition).where(AlgorithmDefinition.code == data.code)
    )
    if existing.scalar_one_or_none():
        raise ConflictException(detail=f"Algorithm code '{data.code}' already exists")

    algo = AlgorithmDefinition(
        code=data.code,
        name=data.name,
        category=data.category,
        description=data.description,
        model_type=data.model_type,
        default_weights=data.default_weights,
        default_config=data.default_config,
        supported_events=data.supported_events,
        icon=data.icon,
        is_builtin=data.is_builtin,
    )
    db.add(algo)
    await db.flush()
    await db.refresh(algo)
    return algo


async def update_algorithm(
    db: AsyncSession, code: str, data: AlgorithmUpdate
) -> AlgorithmDefinition:
    algo = await get_algorithm(db, code)
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(algo, field, value)
    await db.flush()
    await db.refresh(algo)
    return algo
