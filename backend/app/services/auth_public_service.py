"""Public auth-adjacent flows (access requests, password reset requests)."""

import logging
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.user import User
from app.schemas.auth_public_schema import AccessRequestBody, ForgotPasswordBody
from app.services import audit_service

logger = logging.getLogger(__name__)


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    forwarded = request.headers.get("x-forwarded-for")
    ip = (forwarded.split(",")[0].strip() if forwarded else None) or (
        request.client.host if request.client else None
    )
    return ip, request.headers.get("user-agent")


async def submit_access_request(
    db: AsyncSession,
    body: AccessRequestBody,
    request: Request,
) -> dict[str, str]:
    ip, ua = _client_meta(request)
    detail: dict[str, Any] = {
        "email": body.email,
        "full_name": body.full_name,
        "company_name": body.company_name,
    }
    if body.phone:
        detail["phone"] = body.phone
    if body.message:
        detail["message"] = body.message

    await audit_service.log_action(
        db,
        action="access_request",
        resource_type="auth",
        resource_id=body.email,
        detail=detail,
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()

    await _maybe_notify_platform(
        subject=f"[IVAP] Platform access request — {body.company_name}",
        body=(
            f"Access request from {body.full_name} <{body.email}>\n"
            f"Company: {body.company_name}\n"
            f"Phone: {body.phone or '—'}\n"
            f"Message: {body.message or '—'}\n"
        ),
    )
    return {
        "message": "Your request has been received. Our team will contact you shortly."
    }


async def submit_forgot_password(
    db: AsyncSession,
    body: ForgotPasswordBody,
    request: Request,
) -> dict[str, str]:
    ip, ua = _client_meta(request)
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    await audit_service.log_action(
        db,
        action="password_reset_request",
        resource_type="auth",
        resource_id=body.email,
        detail={"email": body.email, "user_found": user is not None},
        user_id=user.id if user else None,
        company_id=user.company_id if user else None,
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()

    if user and user.is_active:
        await _maybe_notify_platform(
            subject=f"[IVAP] Password reset request — {body.email}",
            body=(
                f"A password reset was requested for {body.email} ({user.full_name}).\n"
                "Please assist the user through your organization's admin process.\n"
            ),
        )
        await _maybe_email_user(
            body.email,
            subject="IVAP Vision — Password reset request received",
            body=(
                "We received your password reset request.\n\n"
                "Account recovery is managed by your organization administrator. "
                "If you did not request this, you can ignore this email.\n\n"
                "— IVAP Vision Platform\n"
            ),
        )

    return {
        "message": (
            "If an account exists for this email, instructions have been sent. "
            "Otherwise contact your organization administrator."
        )
    }


async def _maybe_notify_platform(*, subject: str, body: str) -> None:
    cfg = get_settings()
    admin = (cfg.SMTP_FROM or cfg.SMTP_USER or "").strip()
    if not admin or not _smtp_ready():
        logger.info("Access/password request logged (SMTP not configured): %s", subject)
        return
    try:
        from app.services.notification_providers import EmailProvider

        provider = EmailProvider(
            cfg.SMTP_HOST,
            int(cfg.SMTP_PORT or 587),
            cfg.SMTP_USER,
            cfg.SMTP_PASSWORD,
            from_email=cfg.SMTP_FROM or cfg.SMTP_USER,
        )
        await provider.send(admin, subject, body)
    except Exception:
        logger.warning("Failed to send platform notification email", exc_info=True)


async def _maybe_email_user(to: str, *, subject: str, body: str) -> None:
    if not _smtp_ready():
        return
    cfg = get_settings()
    try:
        from app.services.notification_providers import EmailProvider

        provider = EmailProvider(
            cfg.SMTP_HOST,
            int(cfg.SMTP_PORT or 587),
            cfg.SMTP_USER,
            cfg.SMTP_PASSWORD,
            from_email=cfg.SMTP_FROM or cfg.SMTP_USER,
        )
        await provider.send(to, subject, body)
    except Exception:
        logger.warning(
            "Failed to send user notification email to %s", to, exc_info=True
        )


def _smtp_ready() -> bool:
    cfg = get_settings()
    return bool(cfg.SMTP_HOST and cfg.SMTP_USER and cfg.SMTP_PASSWORD)
