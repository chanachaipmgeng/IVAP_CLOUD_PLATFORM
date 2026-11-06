"""Endpoints for ``model_drift_alerts`` (Phase 1.4)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select

from app.core.dependencies import (
    DBSession,
    require_permission,
)
from app.core.dependencies import (
    resolve_tenant_company_id as _resolve,
)
from app.core.exceptions import NotFoundException
from app.models.drift_alert import ModelDriftAlert
from app.models.user import User
from app.schemas.drift_alert_schema import DriftAlertListResponse, DriftAlertResponse

router = APIRouter(prefix="/drift-alerts", tags=["Model Drift Alerts"])


@router.get("", response_model=DriftAlertListResponse)
async def list_alerts(
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:read")),
    company_id: UUID | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    alert_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    cid = _resolve(current_user, company_id)
    base = select(ModelDriftAlert).where(ModelDriftAlert.company_id == cid)
    if pipeline_id is not None:
        base = base.where(ModelDriftAlert.pipeline_id == pipeline_id)
    if alert_type:
        base = base.where(ModelDriftAlert.alert_type == alert_type)
    if status_filter:
        base = base.where(ModelDriftAlert.status == status_filter)

    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        (
            await db.execute(
                base.order_by(desc(ModelDriftAlert.created_at))
                .offset(skip)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return DriftAlertListResponse(
        items=[DriftAlertResponse.model_validate(r) for r in rows],
        total=int(total),
    )


@router.put("/{alert_id}/acknowledge", response_model=DriftAlertResponse)
async def acknowledge_alert(
    alert_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _resolve(current_user, company_id)
    alert = await db.scalar(
        select(ModelDriftAlert).where(
            ModelDriftAlert.id == alert_id, ModelDriftAlert.company_id == cid
        )
    )
    if alert is None:
        raise NotFoundException(detail="alert_not_found")
    alert.status = "acknowledged"
    alert.acknowledged_by = current_user.id
    alert.acknowledged_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(alert)
    return DriftAlertResponse.model_validate(alert)


@router.put("/{alert_id}/resolve", response_model=DriftAlertResponse)
async def resolve_alert(
    alert_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _resolve(current_user, company_id)
    alert = await db.scalar(
        select(ModelDriftAlert).where(
            ModelDriftAlert.id == alert_id, ModelDriftAlert.company_id == cid
        )
    )
    if alert is None:
        raise NotFoundException(detail="alert_not_found")
    alert.status = "resolved"
    await db.commit()
    await db.refresh(alert)
    return DriftAlertResponse.model_validate(alert)
