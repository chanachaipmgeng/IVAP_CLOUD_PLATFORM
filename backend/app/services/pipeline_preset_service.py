import json
import os
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.vision import AIModel
from app.schemas.vision_schema import (
    PipelineCreate,
    PipelinePresetResponse,
    PipelineFromPresetCreate,
    PipelineResponse,
)
from app.models.user import User
from app.services import vision_service
from app.core.platform_models import PLATFORM_MODEL_CATALOG

PRESETS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "pipeline_presets")


def get_all_presets() -> list[PipelinePresetResponse]:
    """Load all presets from JSON files in the presets directory."""
    if not os.path.exists(PRESETS_DIR):
        return []

    presets = []
    for filename in os.listdir(PRESETS_DIR):
        if filename.endswith(".json"):
            filepath = os.path.join(PRESETS_DIR, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    presets.append(PipelinePresetResponse(**data))
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Failed to load preset {filename}: {e}")
    
    presets.sort(key=lambda x: x.preset_code)
    return presets


def get_preset_by_code(preset_code: str) -> PipelinePresetResponse | None:
    presets = get_all_presets()
    for p in presets:
        if p.preset_code == preset_code:
            return p
    return None


async def create_pipeline_from_preset(
    db: AsyncSession,
    data: PipelineFromPresetCreate,
    company_id: UUID,
    user: User,
) -> PipelineResponse:
    preset = get_preset_by_code(data.preset_code)
    if not preset:
        raise NotFoundException(detail="Preset not found")

    # Fetch required AIModels for the tenant
    stmt = select(AIModel).where(
        AIModel.company_id == company_id,
        AIModel.is_active == True,
    )
    db_models = (await db.execute(stmt)).scalars().all()

    # Map catalog keys to their expected names
    catalog_key_to_name = {c["key"]: c["name"] for c in PLATFORM_MODEL_CATALOG}
    
    # Map expected names to actual AIModels
    name_to_model = {m.name: m for m in db_models}

    primary_model_id = None
    ai_config = dict(preset.ai_config)
    cascade_config = ai_config.get("cascade", {})
    
    if cascade_config.get("enabled"):
        if "models" not in cascade_config:
            cascade_config["models"] = []
            
        for req in preset.models_required:
            catalog_key = req["catalog_key"]
            expected_name = catalog_key_to_name.get(catalog_key)
            if not expected_name:
                raise BadRequestException(detail=f"Unknown catalog key: {catalog_key}")
                
            tenant_model = name_to_model.get(expected_name)
            if not tenant_model:
                raise BadRequestException(detail=f"Required model {expected_name} not found for this tenant")
            
            # Use the first one as the primary model_id
            if primary_model_id is None:
                primary_model_id = tenant_model.id
                
            cascade_config["models"].append({
                "file_path": tenant_model.file_path,
                "role": req.get("cascade_role")
            })

    if not primary_model_id:
        raise BadRequestException(detail="Preset does not specify any valid models")

    pipeline_create = PipelineCreate(
        camera_id=data.camera_id,
        model_id=primary_model_id,
        name=data.name or preset.name,
        ai_config=ai_config
    )

    pipeline = await vision_service.create_pipeline(db, pipeline_create, user)
    return pipeline
