"""Aggregate event statistics per AI model (via pipelines.model_id)."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, not_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.event import Event
from app.models.vision import AIModel, Pipeline
from app.schemas.vision_schema import (
    AIModelStatsDayRow,
    AIModelStatsResponse,
    AIModelStatsTypeRow,
)


async def get_ai_model_stats(
    db: AsyncSession,
    company_id: UUID,
    model_id: UUID,
    *,
    days: int = 30,
) -> AIModelStatsResponse:
    mres = await db.execute(
        select(AIModel).where(AIModel.id == model_id, AIModel.company_id == company_id),
    )
    model = mres.scalar_one_or_none()
    if model is None:
        raise NotFoundException(detail="AI model not found")

    since = datetime.now(timezone.utc) - timedelta(days=days)

    base_ev = (
        select(Event.id, Event.event_type, Event.confidence, Event.created_at)
        .join(Pipeline, Pipeline.id == Event.pipeline_id)
        .where(
            Pipeline.model_id == model_id,
            Event.company_id == company_id,
            Event.created_at >= since,
            not_(Event.event_type.startswith("PIPELINE_")),
        )
        .subquery("evf")
    )

    total_stmt = select(func.count()).select_from(base_ev)
    total = (await db.execute(total_stmt)).scalar_one() or 0

    avg_stmt = select(func.avg(base_ev.c.confidence)).select_from(base_ev)
    avg_conf = (await db.execute(avg_stmt)).scalar_one()

    day_col = func.date(base_ev.c.created_at)
    day_stmt = (
        select(day_col.label("d"), func.count().label("c"))
        .select_from(base_ev)
        .group_by(day_col)
        .order_by(day_col)
    )
    day_rows = (await db.execute(day_stmt)).all()

    type_stmt = (
        select(base_ev.c.event_type, func.count().label("c"))
        .select_from(base_ev)
        .group_by(base_ev.c.event_type)
        .order_by(func.count().desc())
        .limit(5)
    )
    type_rows = (await db.execute(type_stmt)).all()

    return AIModelStatsResponse(
        model_id=model_id,
        company_id=company_id,
        days=days,
        total_events=int(total),
        avg_confidence=float(avg_conf) if avg_conf is not None else None,
        events_by_day=[
            AIModelStatsDayRow(date=str(r[0]), count=int(r[1]))
            for r in day_rows
            if r[0] is not None
        ],
        top_event_types=[
            AIModelStatsTypeRow(event_type=str(r[0]), count=int(r[1])) for r in type_rows
        ],
    )
