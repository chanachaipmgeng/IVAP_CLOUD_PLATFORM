"""PDPA erasure request flow: request → approve → execute (+ evidence audit).

User scope: clear face embedding, deactivate subject, anonymize profile fields.
Company scope: reuse ``tenant_offboarding_service.purge_tenant_media`` (media-only;
DB company row stays — audit_logs RESTRICT — see docs/pdpa/).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.usage import ErasureRequest
from app.models.user import User
from app.services import (
    audit_service,
    current_user_cache,
    tenant_offboarding_service,
    token_revocation_service,
)

logger = logging.getLogger(__name__)

VALID_SCOPES = frozenset({"user", "company"})
APPROVABLE = frozenset({"pending"})
EXECUTABLE = frozenset({"approved"})


async def create_erasure_request(
    db: AsyncSession,
    *,
    company_id: UUID,
    requested_by: User,
    scope: str = "user",
    subject_user_id: UUID | None = None,
    reason: str | None = None,
    request: Request | None = None,
) -> ErasureRequest:
    scope_norm = (scope or "user").strip().lower()
    if scope_norm not in VALID_SCOPES:
        raise BadRequestException(detail="scope must be 'user' or 'company'")
    if scope_norm == "user":
        if subject_user_id is None:
            raise BadRequestException(
                detail="subject_user_id is required for user-scoped erasure"
            )
        subject = await db.execute(
            select(User).where(
                User.id == subject_user_id,
                User.company_id == company_id,
            )
        )
        if subject.scalar_one_or_none() is None:
            raise NotFoundException(detail="Subject user not found in this company")
    else:
        subject_user_id = None

    row = ErasureRequest(
        id=uuid4(),
        company_id=company_id,
        requested_by_user_id=requested_by.id,
        subject_user_id=subject_user_id,
        scope=scope_norm,
        status="pending",
        reason=reason,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    await audit_service.record(
        db,
        action="pdpa.erasure_requested",
        resource_type="erasure_request",
        actor=requested_by,
        company_id=company_id,
        resource_id=str(row.id),
        request=request,
        detail={
            "scope": scope_norm,
            "subject_user_id": str(subject_user_id) if subject_user_id else None,
        },
    )
    return row


async def list_erasure_requests(
    db: AsyncSession,
    company_id: UUID,
    *,
    limit: int = 50,
) -> list[ErasureRequest]:
    result = await db.execute(
        select(ErasureRequest)
        .where(ErasureRequest.company_id == company_id)
        .order_by(ErasureRequest.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_erasure_request(
    db: AsyncSession,
    request_id: UUID,
    company_id: UUID,
) -> ErasureRequest:
    result = await db.execute(
        select(ErasureRequest).where(
            ErasureRequest.id == request_id,
            ErasureRequest.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Erasure request not found")
    return row


async def approve_erasure_request(
    db: AsyncSession,
    request_id: UUID,
    company_id: UUID,
    *,
    approver: User,
    request: Request | None = None,
    reject: bool = False,
) -> ErasureRequest:
    row = await get_erasure_request(db, request_id, company_id)
    if row.status not in APPROVABLE:
        raise BadRequestException(
            detail=f"Cannot approve/reject request in status '{row.status}'"
        )
    now = datetime.now(UTC)
    row.approved_by_user_id = approver.id
    row.approved_at = now
    row.status = "rejected" if reject else "approved"
    await db.flush()
    await db.refresh(row)
    await audit_service.record(
        db,
        action="pdpa.erasure_rejected" if reject else "pdpa.erasure_approved",
        resource_type="erasure_request",
        actor=approver,
        company_id=company_id,
        resource_id=str(row.id),
        request=request,
        detail={"status": row.status},
    )
    return row


async def _execute_user_erasure(
    db: AsyncSession,
    row: ErasureRequest,
    *,
    redis: Any | None,
) -> dict[str, Any]:
    if row.subject_user_id is None:
        raise BadRequestException(
            detail="subject_user_id missing on user-scoped request"
        )
    result = await db.execute(
        select(User).where(
            User.id == row.subject_user_id,
            User.company_id == row.company_id,
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException(detail="Subject user not found")

    had_face = user.face_embedding is not None
    user.face_embedding = None
    was_active = bool(user.is_active)
    user.is_active = False
    original_email = user.email
    # Anonymize identity while keeping a unique email for UNIQUE constraint.
    user.email = f"erased-{user.id.hex[:12]}@erased.invalid"
    user.full_name = "ERASED"
    await db.flush()

    if redis is not None:
        await current_user_cache.invalidate_cached_user(redis, user.id)
        if was_active:
            await token_revocation_service.revoke_all_for_user(redis, user.id)

    return {
        "scope": "user",
        "subject_user_id": str(user.id),
        "face_embedding_cleared": had_face,
        "deactivated": was_active,
        "email_anonymized_from_domain": (
            original_email.split("@")[-1] if "@" in original_email else None
        ),
        "note": "Audit log rows retained (append-only). Media tied to events not auto-deleted; use retention or company offboarding.",
    }


async def _execute_company_erasure(
    db: AsyncSession,
    row: ErasureRequest,
    *,
    actor: User,
    request: Request | None,
) -> dict[str, Any]:
    report = await tenant_offboarding_service.purge_tenant_media(
        db,
        row.company_id,
        dry_run=False,
        actor=actor,
        request=request,
    )
    return {
        "scope": "company",
        "media_purge": report,
        "note": (
            "Media-only purge completed. Company DB row and audit_logs are retained "
            "(audit_logs RESTRICT + append-only). Full DB purge requires legal sign-off."
        ),
    }


async def execute_erasure_request(
    db: AsyncSession,
    request_id: UUID,
    company_id: UUID,
    *,
    actor: User,
    request: Request | None = None,
    redis: Any | None = None,
) -> ErasureRequest:
    row = await get_erasure_request(db, request_id, company_id)
    if row.status not in EXECUTABLE:
        raise BadRequestException(
            detail=f"Cannot execute request in status '{row.status}' (must be approved)"
        )
    row.status = "executing"
    await db.flush()

    try:
        if row.scope == "user":
            evidence = await _execute_user_erasure(db, row, redis=redis)
        else:
            evidence = await _execute_company_erasure(
                db, row, actor=actor, request=request
            )
        row.evidence = evidence
        row.status = "completed"
        row.executed_at = datetime.now(UTC)
        row.error_message = None
        await db.flush()
        await audit_service.record(
            db,
            action="pdpa.erasure_executed",
            resource_type="erasure_request",
            actor=actor,
            company_id=company_id,
            resource_id=str(row.id),
            request=request,
            detail=evidence,
            after_state={"status": "completed"},
        )
    except Exception as exc:
        row.status = "failed"
        row.error_message = str(exc)[:2000]
        await db.flush()
        await audit_service.record(
            db,
            action="pdpa.erasure_failed",
            resource_type="erasure_request",
            actor=actor,
            company_id=company_id,
            resource_id=str(row.id),
            request=request,
            detail={"error": row.error_message},
        )
        raise
    await db.refresh(row)
    return row
