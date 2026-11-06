import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.platform_models import PLATFORM_MODEL_CATALOG
from app.models.vision import AIModel

logger = logging.getLogger(__name__)


async def provision_starter_models(db: AsyncSession, company_id: uuid.UUID) -> None:
    """
    Provision starter AI Models from the platform catalog to a specific company.
    This operation is idempotent; it skips models that already exist based on file_path.
    """
    # Find existing models for this company
    existing_result = await db.execute(
        select(AIModel.file_path).where(AIModel.company_id == company_id)
    )
    existing_paths = {row[0] for row in existing_result.all() if row[0]}

    models_to_add = []
    for catalog_model in PLATFORM_MODEL_CATALOG:
        if catalog_model["file_path"] in existing_paths:
            continue

        m = AIModel(
            company_id=company_id,
            name=catalog_model["name"],
            model_type=catalog_model["model_type"],
            file_path=catalog_model["file_path"],
            algorithm_code=catalog_model["algorithm_code"],
            version=catalog_model["version"],
            config=catalog_model["config"],
        )
        models_to_add.append(m)

    if models_to_add:
        db.add_all(models_to_add)
        await db.flush()
        logger.info(
            f"Provisioned {len(models_to_add)} starter models for company {company_id}."
        )
