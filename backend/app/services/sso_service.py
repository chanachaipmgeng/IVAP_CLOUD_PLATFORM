"""OIDC SSO — discover providers, authorization redirect, callback + JIT."""

from __future__ import annotations

import json
import logging
import os
import secrets
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx
import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    UnauthorizedException,
)
from app.core.security import hash_password
from app.models.governance import SsoProvider
from app.models.user import User, UserRole
from app.schemas.user_schema import Token

logger = logging.getLogger(__name__)

SSO_STATE_PREFIX = "ai_vision:sso_state:"
SSO_STATE_TTL_SECONDS = 600

# Sentinel id for the deploy-level env IdP (OIDC_* settings).
ENV_PROVIDER_ID = UUID("00000000-0000-4000-8000-000000000001")


@dataclass(frozen=True)
class ResolvedOidcProvider:
    """Unified view of a DB ``SsoProvider`` row or the env IdP."""

    id: UUID
    name: str
    company_id: UUID | None
    issuer: str
    client_id: str
    client_secret: str
    scopes: str
    jit_enabled: bool
    default_role: str
    source: str  # "env" | "db"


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
    settings = get_settings()
    configured = (settings.OIDC_REDIRECT_URI or "").strip()
    if configured:
        return configured
    legacy = (os.environ.get("SSO_OIDC_REDIRECT_URI") or "").strip()
    if legacy:
        return legacy
    api_base = (os.environ.get("SSO_API_PUBLIC_URL") or "http://localhost:8000").rstrip(
        "/"
    )
    return f"{api_base}/api/v1/auth/sso/callback"


def env_oidc_configured() -> bool:
    settings = get_settings()
    return bool(
        (settings.OIDC_ISSUER or "").strip() and (settings.OIDC_CLIENT_ID or "").strip()
    )


def _env_email_domains() -> set[str]:
    settings = get_settings()
    raw = (settings.OIDC_EMAIL_DOMAINS or "").strip()
    if not raw:
        return set()
    return {d.strip().lower() for d in raw.split(",") if d.strip()}


def resolve_env_provider() -> ResolvedOidcProvider | None:
    if not env_oidc_configured():
        return None
    settings = get_settings()
    company_raw = (settings.OIDC_JIT_COMPANY_ID or "").strip()
    company_id: UUID | None = None
    if company_raw:
        try:
            company_id = UUID(company_raw)
        except ValueError as exc:
            raise BadRequestException(
                detail="OIDC_JIT_COMPANY_ID must be a UUID"
            ) from exc
    role = (settings.OIDC_JIT_DEFAULT_ROLE or UserRole.USER.value).strip()
    if role not in {
        UserRole.USER.value,
        UserRole.COMPANY_ADMIN.value,
    }:
        role = UserRole.USER.value
    return ResolvedOidcProvider(
        id=ENV_PROVIDER_ID,
        name=(settings.OIDC_DISPLAY_NAME or "Company SSO").strip() or "Company SSO",
        company_id=company_id,
        issuer=settings.OIDC_ISSUER.strip(),
        client_id=settings.OIDC_CLIENT_ID.strip(),
        client_secret=(settings.OIDC_CLIENT_SECRET or "").strip(),
        scopes="openid email profile",
        jit_enabled=company_id is not None,
        default_role=role,
        source="env",
    )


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


def _resolve_db_provider(row: SsoProvider) -> ResolvedOidcProvider:
    cfg = row.config or {}
    role = str(cfg.get("default_role") or UserRole.USER.value).strip()
    if role not in {UserRole.USER.value, UserRole.COMPANY_ADMIN.value}:
        role = UserRole.USER.value
    jit = bool(cfg.get("jit_provisioning") or cfg.get("jit_enabled"))
    return ResolvedOidcProvider(
        id=row.id,
        name=row.name,
        company_id=row.company_id,
        issuer=(cfg.get("issuer_url") or cfg.get("issuer") or "").strip(),
        client_id=(cfg.get("client_id") or "").strip(),
        client_secret=(cfg.get("client_secret") or "").strip(),
        scopes=(cfg.get("scopes") or "openid email profile").strip(),
        jit_enabled=jit,
        default_role=role,
        source="db",
    )


async def discover_providers_for_email(
    db: AsyncSession,
    email: str,
) -> list[tuple[UUID, str, str]]:
    """Return ``(id, name, provider_type)`` tuples matching the email domain."""
    if not sso_login_enabled():
        return []
    domain = _email_domain(email)
    found: list[tuple[UUID, str, str]] = []

    env = resolve_env_provider()
    if env is not None:
        allowed = _env_email_domains()
        if not allowed or domain in allowed:
            found.append((env.id, env.name, "oidc"))

    result = await db.execute(
        select(SsoProvider)
        .where(SsoProvider.is_active.is_(True), SsoProvider.provider_type == "oidc")
        .order_by(SsoProvider.name)
    )
    for row in result.scalars().all():
        if domain in _provider_domains(row.config or {}):
            found.append((row.id, row.name, row.provider_type))
    return found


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


async def resolve_provider(db: AsyncSession, provider_id: UUID) -> ResolvedOidcProvider:
    if provider_id == ENV_PROVIDER_ID:
        env = resolve_env_provider()
        if env is None:
            raise BadRequestException(detail="Env OIDC IdP is not configured")
        return env
    row = await get_active_oidc_provider(db, provider_id)
    return _resolve_db_provider(row)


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
    provider = await resolve_provider(db, provider_id)
    if not provider.issuer or not provider.client_id:
        raise BadRequestException(detail="SSO provider missing issuer_url or client_id")

    oidc = await _fetch_oidc_config(provider.issuer)
    auth_endpoint = oidc.get("authorization_endpoint")
    if not auth_endpoint:
        raise BadRequestException(detail="OIDC provider missing authorization_endpoint")

    state = secrets.token_urlsafe(32)
    payload = {
        "provider_id": str(provider.id),
        "company_id": str(provider.company_id) if provider.company_id else None,
        "email_hint": (email_hint or "").strip().lower(),
        "source": provider.source,
    }
    await redis.set(
        f"{SSO_STATE_PREFIX}{state}",
        json.dumps(payload),
        ex=SSO_STATE_TTL_SECONDS,
    )

    params = {
        "response_type": "code",
        "client_id": provider.client_id,
        "redirect_uri": oidc_redirect_uri(),
        "scope": provider.scopes,
        "state": state,
    }
    if email_hint:
        params["login_hint"] = email_hint.strip()

    query = httpx.QueryParams(params)
    return f"{auth_endpoint}?{query}"


async def _jit_provision_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    company_id: UUID,
    role: str,
) -> User:
    from app.services import rbac_service

    # Unusable random password — SSO users authenticate via IdP only.
    password = secrets.token_urlsafe(32)
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name or email.split("@")[0],
        role=role,
        company_id=company_id,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    await rbac_service.set_user_primary_role(db, user)
    logger.info(
        "SSO JIT provisioned user=%s company=%s role=%s", email, company_id, role
    )
    return user


async def complete_oidc_callback(
    db: AsyncSession,
    redis: aioredis.Redis,
    *,
    code: str,
    state: str,
    request=None,
) -> Token:
    if not code or not state:
        raise BadRequestException(detail="Missing OIDC code or state")

    raw = await redis.get(f"{SSO_STATE_PREFIX}{state}")
    if raw is None:
        raise BadRequestException(detail="Invalid or expired SSO state")
    await redis.delete(f"{SSO_STATE_PREFIX}{state}")

    state_data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    provider_id = UUID(state_data["provider_id"])
    provider = await resolve_provider(db, provider_id)
    if not provider.issuer or not provider.client_id:
        raise BadRequestException(detail="SSO provider misconfigured")

    oidc = await _fetch_oidc_config(provider.issuer)
    token_endpoint = oidc.get("token_endpoint")
    userinfo_endpoint = oidc.get("userinfo_endpoint")
    if not token_endpoint:
        raise BadRequestException(detail="OIDC provider missing token_endpoint")

    redirect_uri = oidc_redirect_uri()
    email: str | None = None
    full_name = ""
    async with httpx.AsyncClient(timeout=20.0) as client:
        token_resp = await client.post(
            token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": provider.client_id,
                "client_secret": provider.client_secret,
            },
            headers={"Accept": "application/json"},
        )
        if token_resp.status_code >= 400:
            logger.warning("OIDC token exchange failed: %s", token_resp.text[:500])
            raise UnauthorizedException(detail="SSO token exchange failed")
        token_body = token_resp.json()
        access_token = token_body.get("access_token")
        if not access_token:
            raise UnauthorizedException(
                detail="SSO token response missing access_token"
            )

        if userinfo_endpoint:
            ui_resp = await client.get(
                userinfo_endpoint,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if ui_resp.status_code < 400:
                ui = ui_resp.json()
                email = (ui.get("email") or "").strip().lower()
                full_name = (
                    ui.get("name") or ui.get("preferred_username") or ""
                ).strip()

    if not email:
        raise UnauthorizedException(detail="SSO profile did not include email")

    company_id = provider.company_id
    if company_id is None:
        raise ForbiddenException(
            detail="SSO provider has no company_id for tenant mapping"
        )

    result = await db.execute(
        select(User).where(
            User.email == email,
            User.company_id == company_id,
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        if not provider.jit_enabled:
            raise ForbiddenException(
                detail="No IVAP account for this email in the configured tenant"
            )
        user = await _jit_provision_user(
            db,
            email=email,
            full_name=full_name,
            company_id=company_id,
            role=provider.default_role,
        )
        from app.services import audit_service

        await audit_service.record(
            db,
            action="auth.sso_jit_provision",
            resource_type="user",
            resource_id=str(user.id),
            company_id=company_id,
            request=request,
            after_state={
                "email": email,
                "role": provider.default_role,
                "provider_id": str(provider.id),
                "source": provider.source,
            },
        )

    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    from app.services import rbac_service, user_service

    if user.company_id:
        await rbac_service.sync_user_role_assignment(db, user)

    return await user_service.issue_auth_tokens(db, user, redis=redis, request=request)


def frontend_success_redirect(
    access_token: str, refresh_token: str | None = None
) -> str:
    from urllib.parse import quote

    base = _frontend_redirect_base()
    url = f"{base}/auth/sso-complete?access_token={access_token}"
    if refresh_token:
        url += f"&refresh_token={quote(refresh_token)}"
    return url


def frontend_login_error_redirect(error: str) -> str:
    base = _frontend_redirect_base()
    return f"{base}/login?sso_error={error}"
