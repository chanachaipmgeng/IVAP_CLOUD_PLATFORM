import json
import os
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.platform_models import PLATFORM_MODEL_CATALOG
from app.models.user import User
from app.models.vision import AIModel
from app.schemas.vision_schema import (
    PipelineCreate,
    PipelineFromPresetCreate,
    PipelinePresetResponse,
    PipelineResponse,
)
from app.services import vision_service

PRESETS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "pipeline_presets")


def _catalog_keys() -> set[str]:
    return {c["key"] for c in PLATFORM_MODEL_CATALOG}


def preset_catalog_ready(models_required: list[dict] | None) -> bool:
    """True when every required catalog_key exists in PLATFORM_MODEL_CATALOG."""
    known = _catalog_keys()
    for req in models_required or []:
        key = req.get("catalog_key") if isinstance(req, dict) else None
        if key and key not in known:
            return False
    return True


def get_all_presets() -> list[PipelinePresetResponse]:
    """Load all presets from JSON files in the presets directory."""
    if not os.path.exists(PRESETS_DIR):
        return []

    presets = []
    for filename in os.listdir(PRESETS_DIR):
        if filename.endswith(".json"):
            filepath = os.path.join(PRESETS_DIR, filename)
            try:
                with open(filepath, encoding="utf-8") as f:
                    data = json.load(f)
                    data["catalog_ready"] = preset_catalog_ready(
                        data.get("models_required")
                    )
                    presets.append(PipelinePresetResponse(**data))
            except Exception as e:
                import logging

                logging.getLogger(__name__).warning(
                    f"Failed to load preset {filename}: {e}"
                )

    presets.sort(key=lambda x: x.preset_code)
    return presets


def get_preset_by_code(preset_code: str) -> PipelinePresetResponse | None:
    presets = get_all_presets()
    for p in presets:
        if p.preset_code == preset_code:
            return p
    return None


def _weight_basename(file_path: str | None) -> str:
    if not file_path:
        return ""
    return os.path.basename(file_path.replace("\\", "/"))


def resolve_tenant_model_for_catalog_key(
    catalog_key: str,
    db_models: list[AIModel],
) -> AIModel | None:
    """Match tenant AIModel to platform catalog by name, weight basename, or algorithm."""
    catalog_by_key = {c["key"]: c for c in PLATFORM_MODEL_CATALOG}
    entry = catalog_by_key.get(catalog_key)
    if not entry:
        return None

    expected_name = entry["name"]
    expected_file = _weight_basename(entry["file_path"])

    for model in db_models:
        if model.name == expected_name:
            return model

    if expected_file:
        for model in db_models:
            if _weight_basename(model.file_path) == expected_file:
                return model

    algorithm_code = entry.get("algorithm_code")
    if algorithm_code:
        for model in db_models:
            if model.algorithm_code == algorithm_code and (
                not expected_file or _weight_basename(model.file_path) == expected_file
            ):
                return model
        for model in db_models:
            if model.algorithm_code == algorithm_code:
                return model

    return None


def _algorithm_code_for_cascade_role(role: str | None, tenant_model: AIModel) -> str:
    if role == "person_detection":
        return "person_detection"
    if role == "attribute_detection":
        return tenant_model.algorithm_code or "safety_helmet"
    return tenant_model.algorithm_code or (role or "unknown")


def build_worker_models_from_cascade(
    models_required: list[dict],
    resolved: list[tuple[dict, AIModel]],
) -> list[dict]:
    """Build ``ai_config.models[]`` entries the worker cascade loop expects."""
    out: list[dict] = []
    for req, tenant_model in resolved:
        role = req.get("cascade_role")
        entry: dict = {
            "algorithm_code": req.get("algorithm_code")
            or _algorithm_code_for_cascade_role(role, tenant_model),
            "model_type": tenant_model.model_type,
            "model_path": tenant_model.file_path,
        }
        if role == "person_detection":
            entry["confidence"] = 0.45
            entry["detection_labels"] = req.get("detection_labels") or ["person"]
            if req.get("tracker"):
                entry["tracker"] = req.get("tracker")
        if role == "attribute_detection":
            entry["condition"] = "run_only_if_person_detected"
            entry["confidence"] = 0.35
            entry["crop_from_previous"] = True
            entry["crop_target_labels"] = ["person"]
            entry["crop_padding"] = 0.12
        out.append(entry)
    return out


async def create_pipeline_from_preset(
    db: AsyncSession,
    data: PipelineFromPresetCreate,
    company_id: UUID,
    user: User,
) -> PipelineResponse:
    preset = get_preset_by_code(data.preset_code)
    if not preset:
        raise NotFoundException(detail="Preset not found")
    if not preset.catalog_ready:
        raise BadRequestException(
            detail=(
                f"Preset '{preset.preset_code}' is not ready: required model weights "
                "are not in the platform catalog yet"
            )
        )

    # Fetch required AIModels for the tenant
    stmt = select(AIModel).where(
        AIModel.company_id == company_id,
        AIModel.is_active == True,  # noqa: E712 — SQLAlchemy boolean comparison
    )
    db_models = (await db.execute(stmt)).scalars().all()

    primary_model_id = None
    ai_config = dict(preset.ai_config)
    cascade_config = ai_config.get("cascade", {})
    resolved_pairs: list[tuple[dict, AIModel]] = []
    extra_models = preset.ai_config.get("extra_models")
    if not isinstance(extra_models, list):
        extra_models = []

    if cascade_config.get("enabled"):
        cascade_config["models"] = []

        for req in preset.models_required:
            catalog_key = req["catalog_key"]
            tenant_model = resolve_tenant_model_for_catalog_key(catalog_key, db_models)
            if not tenant_model:
                catalog_name = next(
                    (
                        c["name"]
                        for c in PLATFORM_MODEL_CATALOG
                        if c["key"] == catalog_key
                    ),
                    catalog_key,
                )
                raise BadRequestException(
                    detail=f"Required model {catalog_name} not found for this tenant"
                )

            if primary_model_id is None:
                primary_model_id = tenant_model.id

            resolved_pairs.append((req, tenant_model))
            cascade_config["models"].append(
                {
                    "file_path": tenant_model.file_path,
                    "role": req.get("cascade_role"),
                }
            )

        ai_config["models"] = build_worker_models_from_cascade(
            preset.models_required,
            resolved_pairs,
        )
        for extra in extra_models:
            if isinstance(extra, dict) and extra.get("algorithm_code"):
                ai_config["models"].append(dict(extra))
        ai_config.pop("extra_models", None)

    if not primary_model_id and extra_models:
        ai_config["models"] = [
            dict(extra) for extra in extra_models if isinstance(extra, dict)
        ]
        ai_config.pop("extra_models", None)
        for model in db_models:
            if model.file_path:
                primary_model_id = model.id
                break

    if not primary_model_id:
        raise BadRequestException(detail="Preset does not specify any valid models")

    pipeline_create = PipelineCreate(
        camera_id=data.camera_id,
        model_id=primary_model_id,
        name=data.name or preset.name,
        ai_config=ai_config,
    )

    pipeline = await vision_service.create_pipeline(db, pipeline_create, user)
    return pipeline
