import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import get_settings


def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(password=pwd_bytes, salt=salt)
    return hashed_password.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        password_byte_enc = plain_password.encode('utf-8')
        hashed_password_byte_enc = hashed_password.encode('utf-8')
        return bcrypt.checkpw(password=password_byte_enc, hashed_password=hashed_password_byte_enc)
    except ValueError:
        return False


def create_access_token(
    user_id: UUID,
    company_id: UUID | None,
    role: str,
    expires_delta: timedelta | None = None,
    assigned_role_code: str | None = None,
    permissions: list[str] | None = None,
    mfa_pending: bool = False,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(user_id),
        "company_id": str(company_id) if company_id else None,
        "role": role,
        "typ": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": expire,
    }
    if assigned_role_code:
        payload["assigned_role_code"] = assigned_role_code
    if permissions is not None:
        payload["permissions"] = sorted(permissions)
    if mfa_pending:
        # The holder owes a TOTP enrollment: get_current_user restricts this
        # token to the enrollment endpoints. Only stamped when true so existing
        # tokens keep their exact shape.
        payload["mfa_pending"] = True
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(user_id: UUID, company_id: UUID | None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "company_id": str(company_id) if company_id else None,
        "typ": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict | None:
    settings = get_settings()
    try:
        return jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
    except InvalidTokenError:
        return None


def decode_access_token(token: str) -> dict | None:
    payload = decode_token(token)
    if payload is None:
        return None
    # Strict: only tokens explicitly minted as access tokens are accepted.
    if payload.get("typ") != "access":
        return None
    return payload


def decode_refresh_token(token: str) -> dict | None:
    payload = decode_token(token)
    if payload is None:
        return None
    if payload.get("typ") != "refresh":
        return None
    return payload
