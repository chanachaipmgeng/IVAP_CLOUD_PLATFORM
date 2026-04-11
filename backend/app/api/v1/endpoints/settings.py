from fastapi import APIRouter, Depends

from app.core.dependencies import DBSession, require_role
from app.models.user import User
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    CompanySettingResponse,
    NotificationSettingsUpdate,
)
from app.services import setting_service

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=CompanySettingResponse)
async def get_settings(
    db: DBSession,
    current_user: User = Depends(require_role("company_admin")),
):
    return await setting_service.get_settings(db, current_user.company_id)


@router.put("/notifications", response_model=CompanySettingResponse)
async def update_notification_settings(
    data: NotificationSettingsUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("company_admin")),
):
    return await setting_service.update_notification_settings(
        db, current_user.company_id, data
    )


@router.put("/ai-config", response_model=CompanySettingResponse)
async def update_ai_default_config(
    data: AIDefaultConfigUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("company_admin")),
):
    return await setting_service.update_ai_default_config(
        db, current_user.company_id, data
    )
