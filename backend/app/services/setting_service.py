from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import CompanySetting
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    NotificationSettingsUpdate,
    RetentionPolicyUpdate,
    SessionPolicyUpdate,
)
from app.services.session_policy_service import merge_session_policy_update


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
    if "notification_channels" in update_data and update_data["notification_channels"] is not None:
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
