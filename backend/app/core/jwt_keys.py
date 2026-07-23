"""JWT signing keyring with ``kid``-based key rotation.

One *active* key signs new tokens; every issued JWT carries that key's ``kid``
in its header. Every key still in the ring can *verify* the tokens it signed, so
rotating a signing key never logs anyone out:

1. add a new key to ``JWT_SIGNING_KEYS`` (keep the old one), pick a fresh ``kid``
2. point ``JWT_ACTIVE_KID`` at the new ``kid`` — new tokens sign with it
3. let old tokens age out (at most one refresh-token lifetime)
4. drop the retired key from ``JWT_SIGNING_KEYS``

``SECRET_KEY`` is always present in the ring under ``DEFAULT_KID`` so that:
* deployments that never configure rotation keep working unchanged, and
* legacy tokens minted before this change (header carries no ``kid``) still
  verify — they fall back to ``SECRET_KEY``.

Note: ``SECRET_KEY`` also derives the Fernet key for credential-at-rest
encryption (``app/utils/credential_crypto.py``). Rotate JWT keys via
``JWT_SIGNING_KEYS`` — do **not** rotate ``SECRET_KEY`` itself unless you also
re-encrypt stored credentials.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings

#: Kid assigned to ``SECRET_KEY``; also the key legacy (kid-less) tokens verify
#: against. Kept stable so tokens signed with it stay verifiable across restarts.
DEFAULT_KID = "default"


@dataclass(frozen=True)
class Keyring:
    active_kid: str
    keys: dict[str, str]

    @property
    def active_secret(self) -> str:
        return self.keys[self.active_kid]

    def secret_for(self, kid: str | None) -> str | None:
        """Verification secret for a token's ``kid``.

        ``None`` kid → a legacy token predating rotation; verify with the
        default key. An unknown kid returns ``None`` so the caller rejects the
        token instead of trying every key.
        """
        if kid is None:
            return self.keys.get(DEFAULT_KID)
        return self.keys.get(kid)


def _parse_signing_keys(raw: str) -> dict[str, str]:
    """Parse ``JWT_SIGNING_KEYS`` (JSON object ``{kid: secret}``).

    Malformed config is fatal on purpose: a silently-empty ring would fall back
    to ``SECRET_KEY`` and mask a broken rotation.
    """
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JWT_SIGNING_KEYS is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in parsed.items()
    ):
        raise ValueError("JWT_SIGNING_KEYS must be a JSON object of {kid: secret}")
    if DEFAULT_KID in parsed:
        raise ValueError(
            f"JWT_SIGNING_KEYS must not redefine the reserved kid '{DEFAULT_KID}' "
            "(that slot is SECRET_KEY)"
        )
    return {k: v for k, v in parsed.items()}


@lru_cache
def get_keyring() -> Keyring:
    """Build (and cache) the signing keyring from settings.

    Cached like ``get_settings``; call ``get_keyring.cache_clear()`` after
    changing the relevant settings (tests do this).
    """
    settings = get_settings()
    keys: dict[str, str] = {DEFAULT_KID: settings.SECRET_KEY}
    keys.update(_parse_signing_keys(getattr(settings, "JWT_SIGNING_KEYS", "")))

    active = (getattr(settings, "JWT_ACTIVE_KID", "") or "").strip() or DEFAULT_KID
    if active not in keys:
        raise ValueError(
            f"JWT_ACTIVE_KID '{active}' has no matching key "
            "(set it to 'default' or to a kid in JWT_SIGNING_KEYS)"
        )
    return Keyring(active_kid=active, keys=keys)
