import os
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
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
from app.schemas.user_schema import Token, UserCreate, UserUpdate
from app.services import current_user_cache, rbac_service
from app.services.session_policy_service import refresh_token_enabled


async def create_user(db: AsyncSession, data: UserCreate, current_user: User | None = None) -> User:
    if data.role == UserRole.SUPERADMIN and (
        current_user is None or not rbac_service.is_platform_superadmin(current_user)
    ):
        raise ForbiddenException(detail="Only superadmin can create superadmin accounts")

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
    await db.refresh(user)
    if user.company_id:
        await rbac_service.set_user_primary_role(db, user)
    return user


async def issue_auth_tokens(db: AsyncSession, user: User) -> Token:
    if user.company_id:
        await rbac_service.sync_user_role_assignment(db, user)

    assigned_code = await rbac_service.primary_assigned_role_code(db, user)
    permissions = await rbac_service.jwt_permission_claims(db, user)
    access_token = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        role=user.role,
        assigned_role_code=assigned_code,
        permissions=permissions,
    )
    refresh: str | None = None
    if refresh_token_enabled():
        refresh = create_refresh_token(user.id, user.company_id)
    return Token(access_token=access_token, refresh_token=refresh)


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Token:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.hashed_password):
        raise UnauthorizedException(detail="Incorrect email or password")

    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    return await issue_auth_tokens(db, user)


async def refresh_access_token(db: AsyncSession, refresh_token: str) -> Token:
    payload = decode_refresh_token(refresh_token)
    if payload is None:
        raise UnauthorizedException(detail="Invalid or expired refresh token")

    try:
        user_id = UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise UnauthorizedException(detail="Invalid refresh token") from exc

    user = await get_user_by_id(db, user_id)
    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    return await issue_auth_tokens(db, user)


async def get_user_by_id(db: AsyncSession, user_id: UUID, company_id: UUID | None = None) -> User:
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

    count_result = await db.execute(
        select(func.count()).select_from(User).where(wf)
    )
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

    if await rbac_service.user_has_any_role(db, current_user, UserRole.COMPANY_ADMIN.value):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")
        if data.role == UserRole.SUPERADMIN:
            raise ForbiddenException(detail="Cannot assign superadmin role")

    update_data = data.model_dump(exclude_unset=True)
    role_changed = "role" in update_data
    for field, value in update_data.items():
        setattr(user, field, value)

    await db.flush()
    if role_changed and user.company_id:
        await rbac_service.set_user_primary_role(db, user)
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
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

    if await rbac_service.user_has_any_role(db, current_user, UserRole.COMPANY_ADMIN.value):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot deactivate users from another company")

    user.is_active = False
    await db.flush()
    await db.refresh(user)
    await current_user_cache.invalidate_cached_user(redis, user.id)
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
    from fastapi import HTTPException

    from app.core.exceptions import BadRequestException
    from app.services.embedding_service import extract_embedding, insightface_runtime_available
    from app.services.face_enroll_queue import enqueue_face_enroll_job

    user = await get_user_by_id(db, user_id)

    if await rbac_service.user_has_any_role(db, current_user, UserRole.COMPANY_ADMIN.value):
        if user.company_id != current_user.company_id:
            raise ForbiddenException(detail="Cannot update users from another company")

    always_queue = os.environ.get("FACE_ENROLL_ALWAYS_QUEUE", "").lower() in ("1", "true", "yes")
    if always_queue:
        if redis is None:
            raise HTTPException(
                status_code=503,
                detail="Redis is not available; cannot queue face enrollment.",
            )
        try:
            job_id = await enqueue_face_enroll_job(redis, user.id, user.company_id, image_bytes)
        except ValueError as e:
            raise BadRequestException(detail=str(e)) from e
        except PermissionError as e:
            raise HTTPException(
                status_code=503,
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
        raise HTTPException(
            status_code=503,
            detail="Redis is not available; cannot queue face enrollment.",
        )

    try:
        job_id = await enqueue_face_enroll_job(redis, user.id, user.company_id, image_bytes)
    except ValueError as e:
        raise BadRequestException(detail=str(e)) from e
    except PermissionError as e:
        raise HTTPException(
            status_code=503,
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

    if await rbac_service.user_has_any_role(db, current_user, UserRole.COMPANY_ADMIN.value):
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

