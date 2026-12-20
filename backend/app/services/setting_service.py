import os
import uuid as uuid_mod
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    NotFoundException,
    ServiceUnavailableException,
)
from app.models.setting import CompanySetting
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    NotificationSettingsUpdate,
    RetentionPolicyUpdate,
    SessionPolicyUpdate,
    SoundRegistryUpdate,
)
from app.services.media_storage import delete_stored_media, get_media_storage
from app.services.session_policy_service import merge_session_policy_update

#: Fallback when a tenant has never configured a sound registry.
DEFAULT_SOUND_ID = "alert"
#: Detection toast duration when the tenant has never set one.
DEFAULT_TOAST_SECONDS = 9
MIN_TOAST_SECONDS = 3
MAX_TOAST_SECONDS = 30
#: Built-in sound ids shipped with the frontend (assets/sounds/). "none" = silent.
BUILTIN_SOUND_IDS = frozenset({"alert", "chime", "beep", "siren", "none"})
#: Tenant custom-sound upload limits.
_SOUND_MAX_BYTES = 1024 * 1024
_SOUND_MAX_PER_COMPANY = 10
_ALLOWED_SOUND_EXT = (".mp3", ".wav", ".ogg", ".m4a", ".aac")


def _unlink_sound_file(url: str | None) -> None:
    delete_stored_media(url)


def _normalize_custom_sounds(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        sid = item.get("id")
        url = item.get("url")
        if not sid or not url:
            continue
        out.append(
            {
                "id": str(sid),
                "label": str(item.get("label") or sid),
                "url": str(url),
            }
        )
    return out


def _toast_seconds_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < MIN_TOAST_SECONDS or value > MAX_TOAST_SECONDS:
        return None
    return value


def _normalize_toast_by_type(raw: object) -> dict[str, int]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, int] = {}
    for key, value in raw.items():
        seconds = _toast_seconds_or_none(value)
        if seconds is None:
            continue
        out[str(key)] = seconds
    return out


def normalize_sound_registry(raw: dict | None) -> dict:
    """Return a well-formed registry, including toast duration defaults."""
    raw = raw or {}
    default_sound = raw.get("default_sound") or DEFAULT_SOUND_ID
    by_type = raw.get("by_type")
    if not isinstance(by_type, dict):
        by_type = {}
    else:
        by_type = {str(k): str(v) for k, v in by_type.items() if v}
    custom_sounds = _normalize_custom_sounds(raw.get("custom_sounds"))
    toast_seconds = _toast_seconds_or_none(raw.get("toast_seconds"))
    return {
        "default_sound": str(default_sound),
        "by_type": by_type,
        "custom_sounds": custom_sounds,
        "toast_seconds": toast_seconds or DEFAULT_TOAST_SECONDS,
        "toast_by_type": _normalize_toast_by_type(raw.get("toast_by_type")),
    }


def _valid_sound_ids(registry: dict) -> set[str]:
    """Built-in ids plus this tenant's custom sound ids."""
    return set(BUILTIN_SOUND_IDS) | {c["id"] for c in registry.get("custom_sounds", [])}


async def get_settings(db: AsyncSession, company_id: UUID) -> CompanySetting:
    result = await db.execute(
        select(CompanySetting).where(CompanySetting.company_id == company_id)
    )
    settings = result.scalar_one_or_none()
    if settings is None:
        settings = CompanySetting(company_id=company_id)
        db.add(settings)
        await db.flush()
        await db.refresh(settings)
    return settings


async def update_notification_settings(
    db: AsyncSession,
    company_id: UUID,
    data: NotificationSettingsUpdate,
) -> CompanySetting:
    settings = await get_settings(db, company_id)

    update_data = data.model_dump(exclude_unset=True)
    if (
        "notification_channels" in update_data
        and update_data["notification_channels"] is not None
    ):
        incoming = update_data.pop("notification_channels") or {}
        base = dict(settings.notification_channels or {})
        for key, value in incoming.items():
            if value is None:
                base.pop(key, None)
            else:
                base[key] = value
        settings.notification_channels = base
    for field, value in update_data.items():
        setattr(settings, field, value)

    await db.flush()
    await db.refresh(settings)
    return settings


async def update_ai_default_config(
    db: AsyncSession,
    company_id: UUID,
    data: AIDefaultConfigUpdate,
) -> CompanySetting:
    settings = await get_settings(db, company_id)
    if data.ai_default_config is None:
        settings.ai_default_config = None
    else:
        merged = {**(settings.ai_default_config or {}), **data.ai_default_config}
        settings.ai_default_config = merged
    await db.flush()
    await db.refresh(settings)
    return settings


async def update_session_policy(
    db: AsyncSession,
    company_id: UUID,
    data: SessionPolicyUpdate,
) -> CompanySetting:
    settings = await get_settings(db, company_id)
    settings.session_policy = merge_session_policy_update(settings.session_policy, data)
    await db.flush()
    await db.refresh(settings)
    return settings


async def update_security_policy(
    db: AsyncSession,
    company_id: UUID,
    roles: list[str] | None,
) -> CompanySetting:
    """Set which roles this tenant requires TOTP from (on top of the platform floor)."""
    from app.services.mfa_policy_service import merge_security_policy_update

    settings = await get_settings(db, company_id)
    settings.security_policy = merge_security_policy_update(
        settings.security_policy, roles
    )
    await db.flush()
    await db.refresh(settings)
    return settings


async def get_sound_registry(db: AsyncSession, company_id: UUID) -> dict:
    """Read the tenant's normalized event-sound registry (safe for all users)."""
    settings = await get_settings(db, company_id)
    return normalize_sound_registry(settings.sound_registry)


async def update_sound_registry(
    db: AsyncSession,
    company_id: UUID,
    data: SoundRegistryUpdate,
) -> dict:
    """Merge a sound-registry update. Only sent fields change; a ``null`` entry
    in ``by_type`` or ``toast_by_type`` removes that event-type override."""
    settings = await get_settings(db, company_id)
    current = normalize_sound_registry(settings.sound_registry)
    valid_ids = _valid_sound_ids(current)
    update_data = data.model_dump(exclude_unset=True)

    if update_data.get("default_sound"):
        if update_data["default_sound"] not in valid_ids:
            raise BadRequestException(
                detail=f"Unknown sound id: {update_data['default_sound']}"
            )
        current["default_sound"] = update_data["default_sound"]

    if "by_type" in update_data and update_data["by_type"] is not None:
        by_type = dict(current["by_type"])
        for key, value in update_data["by_type"].items():
            if value is None:
                by_type.pop(key, None)
            else:
                if value not in valid_ids:
                    raise BadRequestException(
                        detail=f"Unknown sound id for {key}: {value}"
                    )
                by_type[key] = value
        current["by_type"] = by_type

    if "toast_seconds" in update_data and update_data["toast_seconds"] is not None:
        current["toast_seconds"] = update_data["toast_seconds"]

    if "toast_by_type" in update_data and update_data["toast_by_type"] is not None:
        toast_by_type = dict(current["toast_by_type"])
        for key, value in update_data["toast_by_type"].items():
            if value is None:
                toast_by_type.pop(key, None)
            else:
                toast_by_type[key] = value
        current["toast_by_type"] = toast_by_type

    settings.sound_registry = current
    await db.flush()
    await db.refresh(settings)
    return normalize_sound_registry(settings.sound_registry)


async def add_custom_sound(
    db: AsyncSession,
    company_id: UUID,
    file_content: bytes,
    original_filename: str,
    label: str | None,
) -> dict:
    """Store an uploaded audio file and register it as a tenant custom sound."""
    ext = os.path.splitext(original_filename or "")[1].lower()
    if ext not in _ALLOWED_SOUND_EXT:
        raise BadRequestException(
            detail="Sound must be an audio file (mp3, wav, ogg, m4a, aac)",
        )
    if not file_content:
        raise BadRequestException(detail="Empty audio file")
    if len(file_content) > _SOUND_MAX_BYTES:
        raise BadRequestException(detail="Sound too large (max 1MB)")

    settings = await get_settings(db, company_id)
    registry = normalize_sound_registry(settings.sound_registry)
    if len(registry["custom_sounds"]) >= _SOUND_MAX_PER_COMPANY:
        raise BadRequestException(
            detail=f"Custom sound limit reached (max {_SOUND_MAX_PER_COMPANY})",
        )

    token = uuid_mod.uuid4().hex[:10]
    fname = f"{company_id}_{token}{ext}"
    try:
        url = get_media_storage().save("tenant_sounds", fname, file_content)
    except PermissionError as e:
        raise ServiceUnavailableException(
            detail=(
                "Cannot write tenant sound files under tenant_sounds. "
                "Rebuild the API image (entrypoint fixes volume permissions) or fix ownership of "
                "/app/tenant_sounds for the API process."
            ),
        ) from e

    clean_label = (
        label or os.path.splitext(original_filename or "")[0] or "Custom sound"
    ).strip()
    registry["custom_sounds"].append(
        {
            "id": f"custom_{token}",
            "label": clean_label[:80],
            "url": url,
        }
    )
    settings.sound_registry = registry
    await db.flush()
    await db.refresh(settings)
    return normalize_sound_registry(settings.sound_registry)


async def delete_custom_sound(
    db: AsyncSession,
    company_id: UUID,
    sound_id: str,
) -> dict:
    """Remove a custom sound (file + registry entry) and drop references to it."""
    settings = await get_settings(db, company_id)
    registry = normalize_sound_registry(settings.sound_registry)
    match = next((c for c in registry["custom_sounds"] if c["id"] == sound_id), None)
    if match is None:
        raise NotFoundException(detail="Custom sound not found")

    _unlink_sound_file(match.get("url"))
    registry["custom_sounds"] = [
        c for c in registry["custom_sounds"] if c["id"] != sound_id
    ]
    # Drop dangling references so playback falls back to the default.
    if registry["default_sound"] == sound_id:
        registry["default_sound"] = DEFAULT_SOUND_ID
    registry["by_type"] = {
        k: v for k, v in registry["by_type"].items() if v != sound_id
    }

    settings.sound_registry = registry
    await db.flush()
    await db.refresh(settings)
    return normalize_sound_registry(settings.sound_registry)


async def update_retention_policy(
    db: AsyncSession,
    company_id: UUID,
    data: RetentionPolicyUpdate,
) -> CompanySetting:
    """Merge the provided retention days into the tenant's retention_policy.
    Only fields sent are changed; others keep their value / global default.
    Consumed by company_quota_service.get_effective_retention_days."""
    settings = await get_settings(db, company_id)
    incoming = data.model_dump(exclude_unset=True)
    merged = dict(settings.retention_policy or {})
    merged.update(incoming)
    settings.retention_policy = merged
    await db.flush()
    await db.refresh(settings)
    return settings
