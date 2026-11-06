import logging
import os
import uuid as uuid_mod
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ServiceUnavailableException,
    UnauthorizedException,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.models.governance import Role, UserRoleAssignment
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.schemas.user_schema import Token, UserCreate, UserEmployeeProfile, UserUpdate
from app.services import (
    audit_service,
    current_user_cache,
    rbac_service,
    token_revocation_service,
)
from app.services.media_storage import delete_stored_media, get_media_storage
from app.services.session_policy_service import refresh_token_enabled

logger = logging.getLogger(__name__)

_AVATAR_MAX_BYTES = 5 * 1024 * 1024
_ALLOWED_AVATAR_EXT = (".jpg", ".jpeg", ".png", ".webp")


def _unlink_avatar_file(avatar_url: str | None) -> None:
    delete_stored_media(avatar_url)


def _merge_employee_profile(user: User, profile: UserEmployeeProfile | dict) -> None:
    data = (
        profile.model_dump(exclude_unset=True)
        if isinstance(profile, UserEmployeeProfile)
        else profile
    )
    prefs = dict(user.ui_preferences or {})
    ep = dict(prefs.get("employee_profile") or {})
    for key, value in data.items():
        if value == "":
            ep[key] = None
        else:
            ep[key] = value
    prefs["employee_profile"] = ep
    user.ui_preferences = prefs


def _apply_profile_on_create(user: User, profile: UserEmployeeProfile | None) -> None:
    if profile is not None:
        _merge_employee_profile(user, profile)


async def create_user(
    db: AsyncSession, data: UserCreate, current_user: User | None = None
) -> User:
    if data.role == UserRole.SUPERADMIN and (
        current_user is None or not rbac_service.is_platform_superadmin(current_user)
    ):
        raise ForbiddenException(
            detail="Only superadmin can create superadmin accounts"
        )

    if data.company_id:
        existing = await db.execute(
            select(User).where(
                User.email == data.email,
                User.company_id == data.company_id,
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(detail="Email already registered in this company")
    else:
        existing = await db.execute(
            select(User).where(
                User.email == data.email,
                User.company_id.is_(None),
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(detail="Email already registered")

    user = User(
        email=data.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
        company_id=data.company_id,
    )
    db.add(user)
    await db.flush()
    _apply_profile_on_create(user, data.employee_profile)
    if data.employee_profile is not None:
        await db.flush()
    await db.refresh(user)
    if user.company_id:
        await rbac_service.set_user_primary_role(db, user)
    return user


async def issue_auth_tokens(
    db: AsyncSession,
    user: User,
    redis=None,
    request=None,
) -> Token:
    if user.company_id:
        await rbac_service.sync_user_role_assignment(db, user)

    assigned_code = await rbac_service.primary_assigned_role_code(db, user)
    permissions = await rbac_service.jwt_permission_claims(db, user)
    mfa_pending = await mfa_enrollment_pending(db, user)
    access_token = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        role=user.role,
        assigned_role_code=assigned_code,
        permissions=permissions,
        mfa_pending=mfa_pending,
    )
    refresh: str | None = None
    if refresh_token_enabled():
        refresh = create_refresh_token(user.id, user.company_id)

    if redis is not None:
        from app.core.security import decode_access_token
        from app.services import session_service

        payload = decode_access_token(access_token)
        if payload is not None:
            await session_service.register_session(
                redis, user.id, payload, request=request
            )

    return Token(
        access_token=access_token,
        refresh_token=refresh,
        mfa_setup_required=mfa_pending,
    )


async def mfa_enrollment_required(db: AsyncSession, user: User) -> bool:
    """Does policy demand TOTP from this user's role?

    Superadmins have no company settings, so with an empty platform floor there
    is nothing to look up — skip the query entirely.
    """
    from app.services import mfa_policy_service, setting_service

    if not mfa_policy_service.platform_required_roles() and user.company_id is None:
        return False
    company_settings = None
    if user.company_id is not None:
        company_settings = await setting_service.get_settings(db, user.company_id)
    return mfa_policy_service.mfa_required_for(user, company_settings)


async def mfa_enrollment_pending(db: AsyncSession, user: User) -> bool:
    """Required by policy but not yet enrolled.

    Evaluated once per token issue (login / refresh / SSO) rather than per
    request — the answer rides along in the access token as ``mfa_pending``.
    Enrolling therefore takes effect on the next refresh, which the frontend
    triggers right after ``/auth/mfa/enable``.
    """
    if bool(user.mfa_enabled):
        return False
    return await mfa_enrollment_required(db, user)


_LOGIN_FAIL_KEY = "ivap:auth:login_fail:{email}"
_LOGIN_LOCK_KEY = "ivap:auth:login_lock:{email}"


async def _record_failed_login(
    db: AsyncSession, email_key: str, redis, request
) -> None:
    """Count a failed attempt; lock the account once the threshold is hit."""
    from app.core.config import get_settings

    settings = get_settings()
    try:
        count = int(await redis.incr(_LOGIN_FAIL_KEY.format(email=email_key)))
        await redis.expire(
            _LOGIN_FAIL_KEY.format(email=email_key),
            settings.LOGIN_FAILED_WINDOW_MINUTES * 60,
        )
        if count >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
            await redis.set(
                _LOGIN_LOCK_KEY.format(email=email_key),
                "1",
                ex=settings.LOGIN_LOCKOUT_MINUTES * 60,
            )
            await audit_service.record(
                db,
                action="auth.account_locked",
                resource_type="auth",
                resource_id=email_key,
                request=request,
                detail={
                    "failed_attempts": count,
                    "lockout_minutes": settings.LOGIN_LOCKOUT_MINUTES,
                },
            )
    except Exception:
        logger.exception("Failed-login tracking unavailable")


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
    redis=None,
    request=None,
    otp_code: str | None = None,
) -> Token:
    email_key = email.strip().lower()

    if redis is not None:
        try:
            locked = await redis.get(_LOGIN_LOCK_KEY.format(email=email_key))
        except Exception:
            locked = None
        if locked:
            raise ForbiddenException(
                detail="Too many failed login attempts. Account temporarily locked — try again later."
            )

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.hashed_password):
        if redis is not None:
            await _record_failed_login(db, email_key, redis, request)
        raise UnauthorizedException(detail="Incorrect email or password")

    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    if user.mfa_enabled and user.mfa_secret:
        from app.core.totp import verify_totp

        if not otp_code:
            # Password was correct — tell the client to prompt for the code.
            raise UnauthorizedException(detail="MFA code required")
        if not verify_totp(user.mfa_secret, otp_code):
            if redis is not None:
                await _record_failed_login(db, email_key, redis, request)
            raise UnauthorizedException(detail="Invalid MFA code")

    if redis is not None:
        try:
            await redis.delete(_LOGIN_FAIL_KEY.format(email=email_key))
        except Exception:
            pass

    return await issue_auth_tokens(db, user, redis=redis, request=request)


# ── MFA (TOTP) ──


async def setup_mfa(db: AsyncSession, user_id: UUID) -> tuple[str, str, str]:
    """Generate + store a pending TOTP secret; MFA activates only on enable_mfa.

    Returns ``(secret, otpauth_url, qr_svg)`` — the QR is what users actually
    scan; the secret stays in the response as the manual-entry fallback."""
    from app.core.totp import generate_secret, otpauth_qr_svg, otpauth_url

    user = await get_user_by_id(db, user_id)
    if user.mfa_enabled:
        raise BadRequestException(detail="MFA is already enabled — disable it first")

    secret = generate_secret()
    user.mfa_secret = secret
    await db.flush()
    url = otpauth_url(secret, user.email)
    return secret, url, otpauth_qr_svg(url)


async def enable_mfa(db: AsyncSession, user_id: UUID, code: str, redis=None) -> User:
    """Verify the first code against the pending secret and switch MFA on."""
    from app.core.totp import verify_totp

    user = await get_user_by_id(db, user_id)
    if not user.mfa_secret:
        raise BadRequestException(detail="Run MFA setup first")
    if user.mfa_enabled:
        raise BadRequestException(detail="MFA is already enabled")
    if not verify_totp(user.mfa_secret, code):
        raise BadRequestException(detail="Invalid MFA code")

    user.mfa_enabled = True
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    return user


async def disable_mfa(db: AsyncSession, user_id: UUID, code: str, redis=None) -> User:
    """Self-service disable — requires a currently valid code."""
    from app.core.totp import verify_totp

    user = await get_user_by_id(db, user_id)
    if not user.mfa_enabled or not user.mfa_secret:
        raise BadRequestException(detail="MFA is not enabled")
    # A required role cannot opt out — otherwise the enrollment gate would just
    # bounce them straight back into setup on the next login.
    if await mfa_enrollment_required(db, user):
        raise ForbiddenException(
            detail="MFA is required for your role and cannot be disabled"
        )
    if not verify_totp(user.mfa_secret, code):
        raise BadRequestException(detail="Invalid MFA code")

    user.mfa_enabled = False
    user.mfa_secret = None
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    return user


async def refresh_access_token(
    db: AsyncSession,
    refresh_token: str,
    redis=None,
    request=None,
) -> Token:
    payload = decode_refresh_token(refresh_token)
    if payload is None:
        raise UnauthorizedException(detail="Invalid or expired refresh token")

    try:
        user_id = UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise UnauthorizedException(detail="Invalid refresh token") from exc

    if redis is not None and await token_revocation_service.is_token_revoked(
        redis, payload
    ):
        # A rotated (single-use) refresh token came back — classic replay/theft
        # signal. Kill every session for this user and leave an audit trail.
        await token_revocation_service.revoke_all_for_user(redis, user_id)
        await audit_service.record(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="auth",
            resource_id=str(user_id),
            request=request,
        )
        raise UnauthorizedException(detail="Invalid or expired refresh token")

    user = await get_user_by_id(db, user_id)
    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    if redis is not None:
        # Rotation: each refresh token is single-use.
        await token_revocation_service.revoke_token(redis, payload)

    return await issue_auth_tokens(db, user, redis=redis, request=request)


async def get_user_by_id(
    db: AsyncSession, user_id: UUID, company_id: UUID | None = None
) -> User:
    query = select(User).where(User.id == user_id)
    if company_id:
        query = query.where(User.company_id == company_id)

    result = await db.execute(query)
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException(detail="User not found")
    return user


async def get_users_by_company(
    db: AsyncSession,
    company_id: UUID,
    skip: int = 0,
    limit: int = 50,
    q: str | None = None,
) -> tuple[list[User], int]:

    filters = [User.company_id == company_id]

    if q is not None and (t := q.strip()):
        term = f"%{t}%"
        filters.append(or_(User.email.ilike(term), User.full_name.ilike(term)))

    wf = and_(*filters)

    count_result = await db.execute(select(func.count()).select_from(User).where(wf))
    total = count_result.scalar_one()

    result = await db.execute(
        select(User)
        .where(wf)
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    users = list(result.scalars().all())
    return users, total


async def list_users_platform(
    db: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 50,
    company_id: UUID | None = None,
    role: str | None = None,
    q: str | None = None,
) -> tuple[list[tuple[User, str | None]], int]:
    """List users across all tenants (and platform superadmins with null ``company_id``)."""
    filters = []
    if company_id is not None:
        filters.append(User.company_id == company_id)
    if role is not None and (r := role.strip()):
        if len(r) > 50:
            raise BadRequestException(detail="Invalid role filter")
        assigned_user_ids = (
            select(UserRoleAssignment.user_id)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(Role.code == r)
        )
        filters.append(
            or_(
                User.id.in_(assigned_user_ids),
                and_(
                    User.role == r,
                    ~User.id.in_(select(UserRoleAssignment.user_id)),
                ),
            )
        )
    if q is not None and (t := q.strip()):
        term = f"%{t}%"
        filters.append(or_(User.email.ilike(term), User.full_name.ilike(term)))

    wf = and_(*filters) if filters else None

    count_stmt = select(func.count()).select_from(User)
    if wf is not None:
        count_stmt = count_stmt.where(wf)
    count_result = await db.execute(count_stmt)
    total = count_result.scalar_one()

    data_stmt = (
        select(User, Company.name)
        .outerjoin(Company, User.company_id == Company.id)
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    if wf is not None:
        data_stmt = data_stmt.where(wf)
    rows_result = await db.execute(data_stmt)
    pairs: list[tuple[User, str | None]] = [
        (row[0], row[1]) for row in rows_result.all()
    ]
    return pairs, total


async def update_user(
    db: AsyncSession,
    user_id: UUID,
    data: UserUpdate,
    current_user: User,
    redis=None,
) -> User:
    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")
        if data.role == UserRole.SUPERADMIN:
            raise ForbiddenException(detail="Cannot assign superadmin role")

    update_data = data.model_dump(exclude_unset=True)
    employee_profile = update_data.pop("employee_profile", None)
    role_changed = "role" in update_data
    for field, value in update_data.items():
        setattr(user, field, value)
    if employee_profile is not None:
        _merge_employee_profile(user, employee_profile)

    await db.flush()
    if role_changed and user.company_id:
        await rbac_service.set_user_primary_role(db, user)
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    if redis is not None and update_data.get("is_active") is False:
        await token_revocation_service.revoke_all_for_user(redis, user.id)
    return user


async def soft_delete_user(
    db: AsyncSession,
    user_id: UUID,
    current_user: User,
    redis=None,
) -> User:
    user = await get_user_by_id(db, user_id)

    if user.id == current_user.id:
        raise ForbiddenException(detail="Cannot deactivate your own account")

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(
                detail="Cannot deactivate users from another company"
            )

    user.is_active = False
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    if redis is not None:
        await token_revocation_service.revoke_all_for_user(redis, user.id)
    return user


@dataclass(frozen=True)
class FaceEnrollQueued:
    """Returned when the API queues enrollment for the GPU worker (no InsightFace on API)."""

    user: User
    job_id: str


async def upload_face_embedding(
    db: AsyncSession,
    user_id: UUID,
    image_bytes: bytes,
    current_user: User,
    redis,
) -> User | FaceEnrollQueued:
    from app.services.embedding_service import (
        extract_embedding,
        insightface_runtime_available,
    )
    from app.services.face_enroll_queue import enqueue_face_enroll_job

    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")

    always_queue = os.environ.get("FACE_ENROLL_ALWAYS_QUEUE", "").lower() in (
        "1",
        "true",
        "yes",
    )
    if always_queue:
        if redis is None:
            raise ServiceUnavailableException(
                detail="Redis is not available; cannot queue face enrollment.",
            )
        try:
            job_id = await enqueue_face_enroll_job(
                redis, user.id, user.company_id, image_bytes
            )
        except ValueError as e:
            raise BadRequestException(detail=str(e)) from e
        except PermissionError as e:
            raise ServiceUnavailableException(
                detail=(
                    "Cannot write face enrollment staging files under snapshots. "
                    "Rebuild the API image (entrypoint fixes volume permissions) or fix ownership of "
                    "/app/snapshots for the API process."
                ),
            ) from e
        await current_user_cache.invalidate_cached_user(redis, user.id)
        return FaceEnrollQueued(user=user, job_id=job_id)

    if insightface_runtime_available():
        embedding = extract_embedding(image_bytes)
        if embedding is None:
            raise BadRequestException(
                detail="No face detected in image. Please upload a clear frontal face photo."
            )

        user.face_embedding = embedding
        await db.flush()
        await db.refresh(user)
        await current_user_cache.invalidate_cached_user(redis, user.id)
        return user

    if redis is None:
        raise ServiceUnavailableException(
            detail="Redis is not available; cannot queue face enrollment.",
        )

    try:
        job_id = await enqueue_face_enroll_job(
            redis, user.id, user.company_id, image_bytes
        )
    except ValueError as e:
        raise BadRequestException(detail=str(e)) from e
    except PermissionError as e:
        raise ServiceUnavailableException(
            detail=(
                "Cannot write face enrollment staging files under snapshots. "
                "Rebuild the API image (entrypoint fixes volume permissions) or fix ownership of "
                "/app/snapshots for the API process."
            ),
        ) from e

    await current_user_cache.invalidate_cached_user(redis, user.id)
    return FaceEnrollQueued(user=user, job_id=job_id)


async def clear_face_embedding(
    db: AsyncSession,
    user_id: UUID,
    current_user: User,
    redis=None,
) -> User:
    """Remove stored face embedding (opt-out from face recognition for this user)."""
    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")

    user.face_embedding = None
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    return user


async def change_password(
    db: AsyncSession,
    user_id: UUID,
    old_password: str,
    new_password: str,
    redis=None,
) -> User:
    user = await get_user_by_id(db, user_id)

    if not verify_password(old_password, user.hashed_password):
        raise BadRequestException(detail="Incorrect old password")

    user.hashed_password = hash_password(new_password)
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    if redis is not None:
        # Every session issued before the password change is now invalid.
        await token_revocation_service.revoke_all_for_user(redis, user.id)
    return user


async def upload_user_avatar(
    db: AsyncSession,
    user_id: UUID,
    file_content: bytes,
    original_filename: str,
    current_user: User,
    redis=None,
) -> User:
    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")

    ext = os.path.splitext(original_filename or "")[1].lower()
    if ext not in _ALLOWED_AVATAR_EXT:
        raise BadRequestException(
            detail="Avatar must be an image (jpg, png, webp)",
        )
    if len(file_content) > _AVATAR_MAX_BYTES:
        raise BadRequestException(detail="Avatar too large (max 5MB)")

    prefs = dict(user.ui_preferences or {})
    _unlink_avatar_file(prefs.get("avatar_url"))

    fname = f"{user_id}_{uuid_mod.uuid4().hex[:10]}{ext or '.jpg'}"
    try:
        prefs["avatar_url"] = get_media_storage().save(
            "user_avatars", fname, file_content
        )
    except PermissionError as e:
        raise ServiceUnavailableException(
            detail=(
                "Cannot write user avatar files under user_avatars. "
                "Fix ownership of /app/user_avatars for the API process."
            ),
        ) from e

    user.ui_preferences = prefs
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    return user


async def delete_user_avatar(
    db: AsyncSession,
    user_id: UUID,
    current_user: User,
    redis=None,
) -> User:
    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(
        db, current_user, UserRole.COMPANY_ADMIN.value
    ):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")

    prefs = dict(user.ui_preferences or {})
    _unlink_avatar_file(prefs.get("avatar_url"))
    prefs.pop("avatar_url", None)
    user.ui_preferences = prefs or None
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
    return user


async def enrich_user_response(db: AsyncSession, user: User):
    from app.schemas.user_schema import UserResponse

    role_map = await rbac_service.bulk_assigned_role_display(db, [user])
    code, name = role_map.get(user.id, (user.role, user.role))
    return UserResponse.from_user(
        user,
        assigned_role_code=code,
        assigned_role_name=name,
    )


async def enrich_user_responses(db: AsyncSession, users: list[User]):
    from app.schemas.user_schema import UserResponse

    role_map = await rbac_service.bulk_assigned_role_display(db, users)
    return [
        UserResponse.from_user(
            user,
            assigned_role_code=role_map.get(user.id, (user.role, user.role))[0],
            assigned_role_name=role_map.get(user.id, (user.role, user.role))[1],
        )
        for user in users
    ]
