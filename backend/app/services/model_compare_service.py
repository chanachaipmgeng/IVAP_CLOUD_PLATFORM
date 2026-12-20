"""Compare two tenant models using their latest completed evaluations."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.model_evaluation import ModelEvaluation
from app.models.vision import AIModel
from app.schemas.ai_studio_schema import ModelCompareResponse, ModelCompareSide
from app.schemas.model_evaluation_schema import EvaluationResponse


def _class_list(model: AIModel) -> list[str] | None:
    cfg = model.config if isinstance(model.config, dict) else {}
    classes = cfg.get("classes")
    if not isinstance(classes, list):
        return None
    names = [str(item).strip() for item in classes if str(item).strip()]
    return names or None


async def _latest_completed(
    db: AsyncSession, *, company_id: UUID, ai_model_id: UUID
) -> ModelEvaluation | None:
    return await db.scalar(
        select(ModelEvaluation)
        .where(
            ModelEvaluation.company_id == company_id,
            ModelEvaluation.ai_model_id == ai_model_id,
            ModelEvaluation.status == "completed",
        )
        .order_by(
            desc(ModelEvaluation.completed_at),
            desc(ModelEvaluation.created_at),
        )
        .limit(1)
    )


async def _side(
    db: AsyncSession, *, company_id: UUID, model_id: UUID
) -> ModelCompareSide:
    model = await db.scalar(
        select(AIModel).where(AIModel.id == model_id, AIModel.company_id == company_id)
    )
    if model is None:
        raise NotFoundException(detail="ai_model_not_found")
    evaluation = await _latest_completed(
        db, company_id=company_id, ai_model_id=model.id
    )
    return ModelCompareSide(
        id=model.id,
        name=model.name,
        version=model.version,
        model_type=model.model_type,
        class_list=_class_list(model),
        evaluation=(
            EvaluationResponse.model_validate(evaluation)
            if evaluation is not None
            else None
        ),
    )


async def compare_models(
    db: AsyncSession,
    *,
    company_id: UUID,
    left_id: UUID,
    right_id: UUID,
) -> ModelCompareResponse:
    if left_id == right_id:
        raise BadRequestException(detail="compare_models_must_differ")
    left = await _side(db, company_id=company_id, model_id=left_id)
    right = await _side(db, company_id=company_id, model_id=right_id)
    return ModelCompareResponse(left=left, right=right)
