"""RFC 6238 TOTP implementation (stdlib-only — no extra dependency).

SHA-1 / 6 digits / 30-second period: the parameters every mainstream
authenticator app (Google Authenticator, Microsoft Authenticator, Authy, 1Password)
uses by default."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

_PERIOD_SECONDS = 30
_DIGITS = 6


def generate_secret() -> str:
    """160-bit random secret, base32 (unpadded) as authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _hotp(secret: str, counter: int) -> str:
    padded = secret.upper() + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (
        10**_DIGITS
    )
    return str(code).zfill(_DIGITS)


def totp_at(secret: str, at: float | None = None) -> str:
    return _hotp(secret, int((time.time() if at is None else at) // _PERIOD_SECONDS))


def verify_totp(secret: str, code: str | None, window: int = 1) -> bool:
    """Accept the current step ± ``window`` steps (clock-drift tolerance)."""
    if not secret or not code:
        return False
    code = code.strip()
    if not (code.isdigit() and len(code) == _DIGITS):
        return False
    now_step = int(time.time() // _PERIOD_SECONDS)
    return any(
        hmac.compare_digest(_hotp(secret, now_step + offset), code)
        for offset in range(-window, window + 1)
    )


def otpauth_url(secret: str, account: str, issuer: str = "IVAP") -> str:
    """otpauth:// URI for QR-code provisioning in authenticator apps."""
    label = f"{quote(issuer)}:{quote(account)}"
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={_DIGITS}&period={_PERIOD_SECONDS}"
    )


def otpauth_qr_svg(url: str, scale: int = 5) -> str:
    """Inline `<svg>` QR for an otpauth URL (empty string if unavailable).

    Error correction M is what authenticator apps expect; ``svg_inline`` emits
    no XML declaration or doctype so the markup can be injected straight into a
    template. Never fails the enrollment call — the setup key is shown alongside
    and remains a complete fallback.
    """
    try:
        import segno
    except ImportError:  # pragma: no cover - dependency is pinned in requirements
        return ""
    try:
        return segno.make(url, error="m").svg_inline(scale=scale)
    except Exception:  # pragma: no cover - defensive
        return ""
