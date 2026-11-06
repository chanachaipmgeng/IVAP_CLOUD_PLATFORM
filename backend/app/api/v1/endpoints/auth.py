from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_role
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.tenant import Company
from app.models.user import User
from app.schemas.auth_public_schema import (
    AccessRequestBody,
    AuthPublicMessageResponse,
    ForgotPasswordBody,
)
from app.schemas.enterprise_governance_schema import SsoDiscoverResponse
from app.schemas.session_schema import SessionListResponse, SessionResponse
from app.schemas.setting_schema import SessionPolicyResponse
from app.schemas.user_schema import (
    ChangePasswordRequest,
    LogoutRequest,
    MfaCodeRequest,
    MfaSetupResponse,
    RefreshTokenRequest,
    Token,
    UserCreate,
    UserLogin,
    UserResponse,
)
from app.services import (
    auth_public_service,
    session_service,
    setting_service,
    sso_service,
    user_service,
)
from app.services.feature_flags import feature_flags
from app.services.session_policy_service import effective_session_policy

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token)
# Per-IP throttle. Deliberately NOT tight: tenants sit behind corporate NAT, so
# one IP == a whole office — 5/min locked out the 6th employee arriving at 9am
# (and broke any parallel E2E run). Brute force against an account is stopped by
# the per-account lockout instead (LOGIN_MAX_FAILED_ATTEMPTS fails →
# LOGIN_LOCKOUT_MINUTES), which this limit does not weaken; the IP cap remains
# as a coarse guard against mass credential-stuffing from a single source.
@limiter.limit("30/minute")
async def login(
    request: Request,
    response: Response,
    data: UserLogin,
    db: DBSession,
    redis: RedisClient,
):
    return await user_service.authenticate_user(
        db,
        data.email,
        data.password,
        redis=redis,
        request=request,
        otp_code=data.otp_code,
    )


@router.post("/refresh", response_model=Token)
@limiter.limit("30/minute")
async def refresh_token(
    request: Request,
    response: Response,
    data: RefreshTokenRequest,
    db: DBSession,
    redis: RedisClient,
):
    """Issue a new access token (and rotated refresh token) from a valid refresh JWT.

    Refresh tokens are single-use: the presented token is revoked and replaced.
    Presenting an already-rotated token revokes every session for the user."""
    return await user_service.refresh_access_token(
        db, data.refresh_token, redis=redis, request=request
    )


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
    data: LogoutRequest | None = None,
):
    """Revoke the presented access token (and refresh token, if supplied)."""
    from app.core.security import decode_access_token, decode_refresh_token
    from app.services import audit_service, token_revocation_service

    auth_header = request.headers.get("authorization", "")
    payload = decode_access_token(auth_header.removeprefix("Bearer "))
    if payload is not None:
        await token_revocation_service.revoke_token(redis, payload)

    if data is not None and data.refresh_token:
        refresh_payload = decode_refresh_token(data.refresh_token)
        if refresh_payload is not None and str(refresh_payload.get("sub")) == str(
            current_user.id
        ):
            await token_revocation_service.revoke_token(redis, refresh_payload)

    await audit_service.record(
        db,
        action="auth.logout",
        resource_type="auth",
        actor=current_user,
        resource_id=str(current_user.id),
        request=request,
    )
    return Response(status_code=204)


@router.get("/session-policy", response_model=SessionPolicyResponse)
async def get_session_policy(db: DBSession, current_user: CurrentUser):
    """Effective idle timeout + platform token TTL for the authenticated tenant."""
    if current_user.company_id is None:
        return effective_session_policy(None)
    settings = await setting_service.get_settings(db, current_user.company_id)
    return effective_session_policy(settings)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
)
@limiter.limit("10/minute")
async def register(
    request: Request,
    response: Response,
    data: UserCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin")),
):
    return await user_service.create_user(db, data, current_user)


@router.post(
    "/access-request",
    response_model=AuthPublicMessageResponse,
    status_code=202,
)
@limiter.limit("5/minute")
async def request_platform_access(
    request: Request,
    response: Response,
    data: AccessRequestBody,
    db: DBSession,
):
    """Public: request IVAP tenant access (logged for platform admins)."""
    payload = await auth_public_service.submit_access_request(db, data, request)
    return AuthPublicMessageResponse(**payload)


@router.post(
    "/forgot-password",
    response_model=AuthPublicMessageResponse,
    status_code=202,
)
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    response: Response,
    data: ForgotPasswordBody,
    db: DBSession,
):
    """Public: password reset request (always returns generic success message)."""
    payload = await auth_public_service.submit_forgot_password(db, data, request)
    return AuthPublicMessageResponse(**payload)


@router.get("/sso/discover", response_model=list[SsoDiscoverResponse])
@limiter.limit("30/minute")
async def sso_discover(
    request: Request,
    response: Response,
    db: DBSession,
    email: str = Query(min_length=3, max_length=255),
):
    """Public: list active OIDC providers matching the email domain."""
    if not sso_service.sso_login_enabled():
        return []
    rows = await sso_service.discover_providers_for_email(db, email)
    return [
        SsoDiscoverResponse(id=pid, name=name, provider_type=ptype)
        for pid, name, ptype in rows
    ]


@router.get("/sso/{provider_id}/start")
@limiter.limit("20/minute")
async def sso_start(
    request: Request,
    response: Response,
    provider_id: UUID,
    db: DBSession,
    redis: RedisClient,
    email: str | None = Query(default=None, max_length=255),
):
    """Redirect browser to the tenant / env IdP authorization endpoint."""
    if not sso_service.sso_login_enabled():
        raise BadRequestException(detail="SSO login is disabled")
    url = await sso_service.build_authorize_url(
        db, redis, provider_id, email_hint=email
    )
    return RedirectResponse(url, status_code=302)


@router.get("/sso/callback")
@limiter.limit("30/minute")
async def sso_callback(
    request: Request,
    response: Response,
    db: DBSession,
    redis: RedisClient,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    """OIDC redirect target — exchanges code and sends user back to the SPA."""
    if error:
        from app.services.sso_service import frontend_login_error_redirect

        return RedirectResponse(frontend_login_error_redirect(error), status_code=302)
    token = await sso_service.complete_oidc_callback(
        db, redis, code=code or "", state=state or "", request=request
    )
    await db.commit()
    return RedirectResponse(
        sso_service.frontend_success_redirect(
            token.access_token,
            token.refresh_token,
        ),
        status_code=302,
    )


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    request: Request,
    redis: RedisClient,
    current_user: CurrentUser,
):
    """List active JWT sessions registered for the current user."""
    from app.core.security import decode_access_token

    current_jti = None
    auth_header = request.headers.get("authorization", "")
    payload = decode_access_token(auth_header.removeprefix("Bearer "))
    if payload is not None:
        current_jti = payload.get("jti")

    rows = await session_service.list_sessions(redis, current_user.id)
    return SessionListResponse(
        items=[
            SessionResponse(
                jti=r.get("jti", ""),
                typ=r.get("typ") or "access",
                created_at=int(r.get("created_at") or 0),
                ip=r.get("ip"),
                user_agent=r.get("user_agent"),
                device=r.get("device"),
                current=bool(current_jti and r.get("jti") == current_jti),
            )
            for r in rows
            if r.get("jti")
        ]
    )


@router.delete("/sessions/{jti}", status_code=204)
async def revoke_session(
    request: Request,
    jti: str,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
):
    """Revoke one session (JWT denylist + drop registry entry)."""
    from app.services import audit_service

    await session_service.revoke_session(redis, current_user.id, jti)
    await audit_service.record(
        db,
        action="auth.session_revoke",
        resource_type="auth",
        actor=current_user,
        resource_id=jti,
        request=request,
    )
    return Response(status_code=204)


@router.delete("/sessions", status_code=204)
async def revoke_all_sessions(
    request: Request,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
):
    """Revoke every active session for the current user (denylist cutoff)."""
    from app.services import audit_service

    count = await session_service.revoke_all_sessions(redis, current_user.id)
    await audit_service.record(
        db,
        action="auth.session_revoke_all",
        resource_type="auth",
        actor=current_user,
        resource_id=str(current_user.id),
        request=request,
        detail={"revoked_sessions": count},
    )
    return Response(status_code=204)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: CurrentUser, db: DBSession):
    plan_tier = None
    max_cameras = None
    if current_user.company_id:
        result = await db.execute(
            select(Company.plan_tier, Company.max_cameras).where(
                Company.id == current_user.company_id
            )
        )
        row = result.first()
        if row:
            plan_tier, max_cameras = row

    return UserResponse.from_user(
        current_user, plan_tier=plan_tier, max_cameras=max_cameras
    )


@router.post("/change-password", response_model=UserResponse)
async def change_password(
    data: ChangePasswordRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
):
    user = await user_service.change_password(
        db=db,
        user_id=current_user.id,
        old_password=data.old_password,
        new_password=data.new_password,
        redis=redis,
    )
    return UserResponse.from_user(user)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
@limiter.limit("5/minute")
async def mfa_setup(
    request: Request, response: Response, db: DBSession, current_user: CurrentUser
):
    """Generate a pending TOTP secret + otpauth URL (QR) for the caller.
    MFA turns on only after /mfa/enable verifies a first code."""
    secret, url, qr_svg = await user_service.setup_mfa(db, current_user.id)
    return MfaSetupResponse(secret=secret, otpauth_url=url, qr_svg=qr_svg)


@router.post("/mfa/enable", response_model=UserResponse)
@limiter.limit("10/minute")
async def mfa_enable(
    request: Request,
    response: Response,
    data: MfaCodeRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
):
    from app.services import audit_service

    user = await user_service.enable_mfa(db, current_user.id, data.code, redis=redis)
    await audit_service.record(
        db,
        action="auth.mfa_enabled",
        resource_type="auth",
        actor=current_user,
        resource_id=str(current_user.id),
        request=request,
    )
    return UserResponse.from_user(user)


@router.post("/mfa/disable", response_model=UserResponse)
@limiter.limit("10/minute")
async def mfa_disable(
    request: Request,
    response: Response,
    data: MfaCodeRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
):
    from app.services import audit_service

    user = await user_service.disable_mfa(db, current_user.id, data.code, redis=redis)
    await audit_service.record(
        db,
        action="auth.mfa_disabled",
        resource_type="auth",
        actor=current_user,
        resource_id=str(current_user.id),
        request=request,
    )
    return UserResponse.from_user(user)


@router.get("/feature-flags")
async def get_feature_flags_public(_current_user: CurrentUser):
    """Current feature toggles for UI (nav, guards). Same in-memory map as superadmin."""
    return feature_flags.all_flags()
