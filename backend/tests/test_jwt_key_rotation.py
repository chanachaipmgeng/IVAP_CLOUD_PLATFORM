"""JWT signing-key rotation via `kid` headers (app/core/jwt_keys.py)."""

import json

import jwt
import pytest

from app.core import jwt_keys, security
from app.core.config import get_settings

_KEY_A = "rotation-key-A-0123456789abcdef0123456789abcdef"
_KEY_B = "rotation-key-B-0123456789abcdef0123456789abcdef"


@pytest.fixture
def keyring_env(monkeypatch):
    """Configure JWT_SIGNING_KEYS / JWT_ACTIVE_KID for one test and rebuild the
    cached keyring around it."""
    s = get_settings()

    def _set(signing_keys: dict | None, active: str = ""):
        monkeypatch.setattr(
            s,
            "JWT_SIGNING_KEYS",
            json.dumps(signing_keys) if signing_keys else "",
            raising=False,
        )
        monkeypatch.setattr(s, "JWT_ACTIVE_KID", active, raising=False)
        jwt_keys.get_keyring.cache_clear()

    yield _set
    monkeypatch.setattr(s, "JWT_SIGNING_KEYS", "", raising=False)
    monkeypatch.setattr(s, "JWT_ACTIVE_KID", "", raising=False)
    jwt_keys.get_keyring.cache_clear()


# ── header shape ──


def test_every_token_carries_a_kid_header():
    from uuid import uuid4

    token = security.create_access_token(uuid4(), None, "operator")
    assert jwt.get_unverified_header(token)["kid"] == jwt_keys.DEFAULT_KID
    # And it round-trips.
    assert security.decode_access_token(token) is not None


def test_default_kid_maps_to_secret_key():
    ring = jwt_keys.get_keyring()
    assert ring.active_secret == get_settings().SECRET_KEY


# ── rotation ──


def test_token_signed_with_retired_key_still_verifies(keyring_env):
    from uuid import uuid4

    # Sign while key A is active.
    keyring_env({"kA": _KEY_A}, active="kA")
    token = security.create_access_token(uuid4(), None, "operator")
    assert jwt.get_unverified_header(token)["kid"] == "kA"

    # Rotate: B becomes active, but A stays in the ring for the overlap window.
    keyring_env({"kA": _KEY_A, "kB": _KEY_B}, active="kB")
    assert security.decode_access_token(token) is not None  # old token still valid
    new_token = security.create_access_token(uuid4(), None, "operator")
    assert jwt.get_unverified_header(new_token)["kid"] == "kB"
    assert security.decode_access_token(new_token) is not None


def test_token_from_dropped_key_is_rejected(keyring_env):
    from uuid import uuid4

    keyring_env({"kA": _KEY_A}, active="kA")
    token = security.create_access_token(uuid4(), None, "operator")

    # Retire key A entirely (rotation window elapsed).
    keyring_env({"kB": _KEY_B}, active="kB")
    assert security.decode_access_token(token) is None


def test_legacy_kidless_token_verifies_against_secret_key():
    """Tokens minted before this change carry no kid; they must still verify."""
    from uuid import uuid4

    settings = get_settings()
    payload = {
        "sub": str(uuid4()),
        "company_id": None,
        "role": "operator",
        "typ": "access",
        "iat": 1,
        "exp": 9999999999,
    }
    legacy = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert "kid" not in jwt.get_unverified_header(legacy)
    assert security.decode_access_token(legacy) is not None


def test_token_signed_with_wrong_secret_for_kid_is_rejected(keyring_env):
    from uuid import uuid4

    keyring_env({"kA": _KEY_A}, active="kA")
    # Forge a token that claims kid kA but is signed with the wrong secret.
    forged = jwt.encode(
        {"sub": str(uuid4()), "typ": "access", "exp": 9999999999},
        "totally-different-secret-0123456789abcdef0123456789",
        algorithm="HS256",
        headers={"kid": "kA"},
    )
    assert security.decode_token(forged) is None


# ── config validation ──


def test_active_kid_must_resolve(keyring_env):
    keyring_env({"kA": _KEY_A}, active="does-not-exist")
    with pytest.raises(ValueError, match="JWT_ACTIVE_KID"):
        jwt_keys.get_keyring()


def test_signing_keys_cannot_shadow_default(keyring_env):
    keyring_env({"default": _KEY_A})
    with pytest.raises(ValueError, match="reserved kid"):
        jwt_keys.get_keyring()


def test_malformed_signing_keys_is_fatal(keyring_env, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "JWT_SIGNING_KEYS", "{not json", raising=False)
    jwt_keys.get_keyring.cache_clear()
    with pytest.raises(ValueError, match="not valid JSON"):
        jwt_keys.get_keyring()


# ── end-to-end through the API ──


@pytest.mark.asyncio
async def test_login_token_survives_a_rotation(client, normal_user, keyring_env):
    keyring_env({"k1": _KEY_A}, active="k1")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert jwt.get_unverified_header(token)["kid"] == "k1"

    # Rotate to k2, keeping k1 for the overlap: the already-issued token works.
    keyring_env({"k1": _KEY_A, "k2": _KEY_B}, active="k2")
    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me.status_code == 200
