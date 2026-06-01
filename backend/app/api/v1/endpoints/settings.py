from fastapi import APIRouter, Depends

from app.core.dependencies import DBSession, require_permission
from app.models.user import User
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    CompanySettingResponse,
    NotificationSettingsUpdate,
    SessionPolicyUpdate,
    TestNotificationRequest,
    TestNotificationResponse,
)
from app.services import setting_service
from app.services.notification_service import test_notification_channel

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=CompanySettingResponse)
async def get_settings(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    return await setting_service.get_settings(db, current_user.company_id)


@router.put("/notifications", response_model=CompanySettingResponse)
async def update_notification_settings(
    data: NotificationSettingsUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    return await setting_service.update_notification_settings(
        db, current_user.company_id, data
    )


@router.post("/test-notification", response_model=TestNotificationResponse)
async def post_test_notification(
    body: TestNotificationRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    raw = await test_notification_channel(
        db, current_user.company_id, body.channel,
    )
    return TestNotificationResponse.model_validate(raw)


@router.put("/ai-config", response_model=CompanySettingResponse)
async def update_ai_default_config(
    data: AIDefaultConfigUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    return await setting_service.update_ai_default_config(
        db, current_user.company_id, data
    )


@router.put("/session-policy", response_model=CompanySettingResponse)
async def update_session_policy_settings(
    data: SessionPolicyUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    return await setting_service.update_session_policy(
        db, current_user.company_id, data
    )
