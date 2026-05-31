"""OIDC SSO — discover providers, authorization redirect, callback token exchange."""

from __future__ import annotations

import json
import logging
import os
import secrets
from typing import Any
from uuid import UUID

import httpx
import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, UnauthorizedException
from app.core.security import create_access_token
from app.models.governance import SsoProvider
from app.models.user import User
from app.schemas.user_schema import Token

logger = logging.getLogger(__name__)

SSO_STATE_PREFIX = "ai_vision:sso_state:"
SSO_STATE_TTL_SECONDS = 600


def sso_login_enabled() -> bool:
    return os.environ.get("ENABLE_SSO_LOGIN", "0") not in ("0", "false", "")


def _frontend_redirect_base() -> str:
    explicit = (os.environ.get("SSO_FRONTEND_REDIRECT_URL") or "").strip()
    if explicit:
        return explicit.rstrip("/")
    origins = os.environ.get("CORS_ORIGINS", "")
    if origins.startswith("["):
        try:
            parsed = json.loads(origins.replace("'", '"'))
            if parsed and isinstance(parsed, list):
                return str(parsed[0]).rstrip("/")
        except json.JSONDecodeError:
            pass
    return "http://localhost:4200"


def oidc_redirect_uri() -> str:
    configured = (os.environ.get("SSO_OIDC_REDIRECT_URI") or "").strip()
    if configured:
        return configured
    api_base = (os.environ.get("SSO_API_PUBLIC_URL") or "http://localhost:8000").rstrip("/")
    return f"{api_base}/api/v1/auth/sso/callback"


def _email_domain(email: str) -> str:
    parts = (email or "").strip().lower().split("@")
    if len(parts) != 2 or not parts[1]:
        raise BadRequestException(detail="Invalid email for SSO discovery")
    return parts[1]


def _provider_domains(config: dict[str, Any]) -> set[str]:
    raw = config.get("email_domains") or config.get("domains") or []
    if isinstance(raw, str):
        raw = [raw]
    return {str(d).strip().lower() for d in raw if str(d).strip()}


async def discover_providers_for_email(
    db: AsyncSession,
    email: str,
) -> list[SsoProvider]:
    if not sso_login_enabled():
        return []
    domain = _email_domain(email)
    result = await db.execute(
        select(SsoProvider)
        .where(SsoProvider.is_active.is_(True), SsoProvider.provider_type == "oidc")
        .order_by(SsoProvider.name)
    )
    providers = []
    for row in result.scalars().all():
        if domain in _provider_domains(row.config or {}):
            providers.append(row)
    return providers


async def get_active_oidc_provider(db: AsyncSession, provider_id: UUID) -> SsoProvider:
    result = await db.execute(
        select(SsoProvider).where(
            SsoProvider.id == provider_id,
            SsoProvider.is_active.is_(True),
            SsoProvider.provider_type == "oidc",
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise BadRequestException(detail="SSO provider not found or inactive")
    return row


async def _fetch_oidc_config(issuer_url: str) -> dict[str, Any]:
    base = issuer_url.rstrip("/")
    url = f"{base}/.well-known/openid-configuration"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()


async def build_authorize_url(
    db: AsyncSession,
    redis: aioredis.Redis,
    provider_id: UUID,
    *,
    email_hint: str | None = None,
) -> str:
    provider = await get_active_oidc_provider(db, provider_id)
    cfg = provider.config or {}
    issuer = (cfg.get("issuer_url") or cfg.get("issuer") or "").strip()
    client_id = (cfg.get("client_id") or "").strip()
    if not issuer or not client_id:
        raise BadRequestException(detail="SSO provider missing issuer_url or client_id")

    oidc = await _fetch_oidc_config(issuer)
    auth_endpoint = oidc.get("authorization_endpoint")
    if not auth_endpoint:
        raise BadRequestException(detail="OIDC provider missing authorization_endpoint")

    state = secrets.token_urlsafe(32)
    payload = {
        "provider_id": str(provider.id),
        "company_id": str(provider.company_id),
        "email_hint": (email_hint or "").strip().lower(),
    }
    await redis.set(
        f"{SSO_STATE_PREFIX}{state}",
        json.dumps(payload),
        ex=SSO_STATE_TTL_SECONDS,
    )

    scopes = (cfg.get("scopes") or "openid email profile").strip()
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": oidc_redirect_uri(),
        "scope": scopes,
        "state": state,
    }
    if email_hint:
        params["login_hint"] = email_hint.strip()

    query = httpx.QueryParams(params)
    return f"{auth_endpoint}?{query}"


async def complete_oidc_callback(
    db: AsyncSession,
    redis: aioredis.Redis,
    *,
    code: str,
    state: str,
) -> Token:
    if not code or not state:
        raise BadRequestException(detail="Missing OIDC code or state")

    raw = await redis.get(f"{SSO_STATE_PREFIX}{state}")
    if raw is None:
        raise BadRequestException(detail="Invalid or expired SSO state")
    await redis.delete(f"{SSO_STATE_PREFIX}{state}")

    state_data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    provider_id = UUID(state_data["provider_id"])
    provider = await get_active_oidc_provider(db, provider_id)
    cfg = provider.config or {}
    issuer = (cfg.get("issuer_url") or cfg.get("issuer") or "").strip()
    client_id = (cfg.get("client_id") or "").strip()
    client_secret = (cfg.get("client_secret") or "").strip()
    if not issuer or not client_id:
        raise BadRequestException(detail="SSO provider misconfigured")

    oidc = await _fetch_oidc_config(issuer)
    token_endpoint = oidc.get("token_endpoint")
    userinfo_endpoint = oidc.get("userinfo_endpoint")
    if not token_endpoint:
        raise BadRequestException(detail="OIDC provider missing token_endpoint")

    redirect_uri = oidc_redirect_uri()
    async with httpx.AsyncClient(timeout=20.0) as client:
        token_resp = await client.post(
            token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
            },
            headers={"Accept": "application/json"},
        )
        if token_resp.status_code >= 400:
            logger.warning("OIDC token exchange failed: %s", token_resp.text[:500])
            raise UnauthorizedException(detail="SSO token exchange failed")
        token_body = token_resp.json()
        access_token = token_body.get("access_token")
        if not access_token:
            raise UnauthorizedException(detail="SSO token response missing access_token")

        email = None
        if userinfo_endpoint:
            ui_resp = await client.get(
                userinfo_endpoint,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if ui_resp.status_code < 400:
                ui = ui_resp.json()
                email = (ui.get("email") or "").strip().lower()

    if not email:
        raise UnauthorizedException(detail="SSO profile did not include email")

    result = await db.execute(
        select(User).where(
            User.email == email,
            User.company_id == provider.company_id,
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise ForbiddenException(
            detail="No IVAP account for this email in the configured tenant"
        )
    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    from app.services import rbac_service

    if user.company_id:
        await rbac_service.sync_user_role_assignment(db, user)

    assigned_code = await rbac_service.primary_assigned_role_code(db, user)
    permissions = await rbac_service.jwt_permission_claims(db, user)
    jwt = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        role=user.role,
        assigned_role_code=assigned_code,
        permissions=permissions,
    )
    return Token(access_token=jwt)


def frontend_success_redirect(token: str) -> str:
    base = _frontend_redirect_base()
    return f"{base}/auth/sso-complete?access_token={token}"


def frontend_login_error_redirect(error: str) -> str:
    base = _frontend_redirect_base()
    return f"{base}/login?sso_error={error}"
