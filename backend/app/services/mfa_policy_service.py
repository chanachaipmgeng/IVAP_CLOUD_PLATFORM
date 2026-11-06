"""Who is *required* to have TOTP enrolled, and whether they still owe it.

Two layers, same shape as the session/retention policies:

* platform floor — ``MFA_REQUIRED_ROLES`` (env, comma-separated role codes).
  Applies to every tenant and to superadmins, who have no company settings.
* tenant policy — ``company_settings.security_policy["mfa_required_roles"]``.
  A tenant may only *add* roles; it can never drop below the platform floor.

Enforcement happens at token-issue time (``issue_auth_tokens`` stamps an
``mfa_pending`` claim) so the per-request check costs no extra query — see
``app/core/dependencies.py``.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.models.setting import CompanySetting
from app.models.user import User

# Roles a policy may name. Keeps a typo'd role from silently locking nobody out
# (or, worse, from being stored and then matching a future role rename).
KNOWN_ROLES: tuple[str, ...] = (
    "superadmin",
    "company_admin",
    "manager",
    "operator",
    "viewer",
)


def platform_required_roles() -> set[str]:
    raw = get_settings().MFA_REQUIRED_ROLES or ""
    return {r.strip().lower() for r in raw.split(",") if r.strip()} & set(KNOWN_ROLES)


def effective_required_roles(settings: CompanySetting | None) -> set[str]:
    """Platform floor ∪ tenant additions."""
    policy = dict(settings.security_policy or {}) if settings else {}
    tenant = policy.get("mfa_required_roles") or []
    if not isinstance(tenant, list):
        tenant = []
    tenant_roles = {str(r).strip().lower() for r in tenant} & set(KNOWN_ROLES)
    return platform_required_roles() | tenant_roles


def mfa_required_for(user: User, settings: CompanySetting | None) -> bool:
    return (user.role or "").strip().lower() in effective_required_roles(settings)


def enrollment_pending(user: User, settings: CompanySetting | None) -> bool:
    """True when the user's role demands TOTP but they have not enrolled yet."""
    return mfa_required_for(user, settings) and not bool(user.mfa_enabled)


def merge_security_policy_update(current: dict | None, roles: list[str] | None) -> dict:
    """Normalise a tenant policy update.

    Unknown roles are dropped rather than rejected so that a role removed from
    the platform later cannot wedge the settings page. The platform floor is not
    stored — it is re-applied at read time, so raising the floor takes effect for
    every tenant without a data migration.
    """
    merged = dict(current or {})
    if roles is None:
        merged.pop("mfa_required_roles", None)
        return merged
    cleaned = sorted({str(r).strip().lower() for r in roles} & set(KNOWN_ROLES))
    merged["mfa_required_roles"] = cleaned
    return merged
