from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.dependencies import CurrentUser, DBSession, require_permission
from app.models.user import User
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    CompanySettingResponse,
    NotificationSettingsUpdate,
    RetentionPolicyUpdate,
    SessionPolicyUpdate,
    SoundRegistryResponse,
    SoundRegistryUpdate,
    TestNotificationRequest,
    TestNotificationResponse,
)
from app.schemas.vision_schema import CompanyProfileResponse, CompanyProfileUpdate
from app.services import company_profile_service, setting_service
from app.services.notification_service import test_notification_channel

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("/company", response_model=CompanyProfileResponse)
async def get_company_profile(
    db: DBSession,
    current_user: CurrentUser,
):
    company_id = company_profile_service.require_tenant_company_id(
        current_user.company_id
    )
    return await company_profile_service.get_company_profile(db, company_id)


@router.put("/company", response_model=CompanyProfileResponse)
async def update_company_profile(
    data: CompanyProfileUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    company_id = company_profile_service.require_tenant_company_id(
        current_user.company_id
    )
    return await company_profile_service.update_company_profile(db, company_id, data)


@router.post("/company/logo", response_model=CompanyProfileResponse)
async def upload_company_logo(
    db: DBSession,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("settings:write")),
):
    company_id = company_profile_service.require_tenant_company_id(
        current_user.company_id
    )
    content = await file.read()
    return await company_profile_service.upload_company_logo(
        db,
        company_id,
        content,
        file.filename or "logo.png",
    )


@router.delete("/company/logo", response_model=CompanyProfileResponse)
async def delete_company_logo(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    company_id = company_profile_service.require_tenant_company_id(
        current_user.company_id
    )
    return await company_profile_service.delete_company_logo(db, company_id)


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


@router.get("/sound-registry", response_model=SoundRegistryResponse)
async def get_sound_registry(
    db: DBSession,
    current_user: CurrentUser,
):
    """Tenant event-sound registry. Readable by any authenticated tenant user so
    every operator's client resolves the same sounds."""
    registry = await setting_service.get_sound_registry(db, current_user.company_id)
    return SoundRegistryResponse.model_validate(registry)


@router.put("/sound-registry", response_model=SoundRegistryResponse)
async def update_sound_registry(
    data: SoundRegistryUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    registry = await setting_service.update_sound_registry(
        db, current_user.company_id, data
    )
    return SoundRegistryResponse.model_validate(registry)


@router.post("/sound-registry/sounds", response_model=SoundRegistryResponse)
async def upload_custom_sound(
    db: DBSession,
    file: UploadFile = File(...),
    label: str | None = Form(default=None),
    current_user: User = Depends(require_permission("settings:write")),
):
    content = await file.read()
    registry = await setting_service.add_custom_sound(
        db, current_user.company_id, content, file.filename or "sound.mp3", label
    )
    return SoundRegistryResponse.model_validate(registry)


@router.delete("/sound-registry/sounds/{sound_id}", response_model=SoundRegistryResponse)
async def delete_custom_sound(
    sound_id: str,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    registry = await setting_service.delete_custom_sound(
        db, current_user.company_id, sound_id
    )
    return SoundRegistryResponse.model_validate(registry)


@router.put("/retention", response_model=CompanySettingResponse)
async def update_retention_policy_settings(
    data: RetentionPolicyUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    return await setting_service.update_retention_policy(
        db, current_user.company_id, data
    )
