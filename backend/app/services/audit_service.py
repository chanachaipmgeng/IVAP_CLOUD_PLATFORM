"""Audit logging service — records user actions for compliance and debugging."""

import logging
from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


def client_meta(request: Request | None) -> tuple[str | None, str | None, str | None]:
    """Extract (ip, user_agent, request_id) from a request, honouring proxies."""
    if request is None:
        return None, None, None
    forwarded = request.headers.get("x-forwarded-for")
    ip = (forwarded.split(",")[0].strip() if forwarded else None) or (
        request.client.host if request.client else None
    )
    request_id = getattr(getattr(request, "state", None), "request_id", None)
    return ip, request.headers.get("user-agent"), request_id


async def record(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    request: Request | None = None,
    actor: Any | None = None,
    resource_id: str | None = None,
    company_id: UUID | None = None,
    detail: dict[str, Any] | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
) -> None:
    """One-liner audit helper for endpoints: pulls actor id/company and request
    metadata (ip / user-agent / request-id) so call sites stay terse. The row is
    flushed onto the request session and committed by ``get_db`` on success.
    """
    ip, ua, request_id = client_meta(request)
    await log_action(
        db,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=getattr(actor, "id", None),
        company_id=company_id
        if company_id is not None
        else getattr(actor, "company_id", None),
        detail=detail,
        ip_address=ip,
        user_agent=ua,
        request_id=request_id,
        before_state=before_state,
        after_state=after_state,
    )


async def log_action(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    user_id: UUID | None = None,
    company_id: UUID | None = None,
    detail: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
) -> None:
    from app.models.audit_log import AuditLog

    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        company_id=company_id,
        detail=detail,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
        before_state=before_state,
        after_state=after_state,
    )
    db.add(entry)
    try:
        await db.flush()
    except Exception:
        logger.warning("Failed to write audit log", exc_info=True)


async def list_audit_logs(
    db: AsyncSession,
    company_id: UUID | None = None,
    user_id: UUID | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list, int]:
    from app.models.audit_log import AuditLog

    query = select(AuditLog)
    count_q = select(func.count()).select_from(AuditLog)

    if company_id is not None:
        query = query.where(AuditLog.company_id == company_id)
        count_q = count_q.where(AuditLog.company_id == company_id)
    if user_id is not None:
        query = query.where(AuditLog.user_id == user_id)
        count_q = count_q.where(AuditLog.user_id == user_id)
    if action:
        query = query.where(AuditLog.action == action)
        count_q = count_q.where(AuditLog.action == action)
    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
        count_q = count_q.where(AuditLog.resource_type == resource_type)

    total = (await db.execute(count_q)).scalar_one()
    rows = (
        (
            await db.execute(
                query.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), total
