"""``GET /system/features`` — runtime feature-flag inspection.

The frontend uses this endpoint to discover *runtime* capability flags so it
can pick sensible defaults without hard-coding them at build time. For
example, the Live page uses the ``mediamtx_publish`` flag to choose between
WebRTC (when the worker publishes annotated streams to MediaMTX) and the
WebSocket fallback (which works in every deploy regardless of MediaMTX).

This endpoint is intentionally **unauthenticated and tenant-agnostic** — it
returns no tenant data, only boolean flags that mirror the worker/API env
configuration. Frontend may cache the response for the session.
"""

from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import get_settings
from app.core.dependencies import DBSession, get_current_user_optional
from app.models.tenant import Company
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/system", tags=["System"])

#: Boolean feature flags a superadmin may override **per tenant** via
#: ``Company.feature_overrides``. Restricted to tenant-meaningful UX/capability
#: toggles — infra flags (kafka, hw_decode, partition maintenance, …) and
#: security flags (rbac_auth, refresh_token_enabled) are intentionally excluded
#: so an override can never break the deployment or weaken auth.
OVERRIDABLE_FEATURE_KEYS: frozenset[str] = frozenset(
    {
        "client_bbox_overlay",
        "data_integration",
        "integration_s3_media",
        "sso_login",
    }
)


def _env_truthy(name: str, default: str = "0") -> bool:
    """Interpret an env var as boolean (``1`` / ``true`` / ``yes`` → True)."""

    raw = os.getenv(name, default)
    if raw is None:
        return False
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _integration_s3_media_enabled() -> bool:
    if not _env_truthy("ENABLE_INTEGRATION_S3_MEDIA", "0"):
        return False
    return bool((os.getenv("INTEGRATION_S3_BUCKET") or "").strip())


class SystemFeaturesResponse(BaseModel):
    """Runtime feature flags surfaced to the frontend.

    Field defaults intentionally mirror the safe/OFF defaults documented in
    ``project-overview`` so the UI can rely on this shape even when the
    endpoint times out.
    """

    mediamtx_publish: bool = False
    """Worker pushes annotated streams to MediaMTX → frontend may use WebRTC."""

    hw_decode: bool = False
    """PyAV+NVDEC hardware video decode is enabled on the worker."""

    inference_backend: str = "local"
    """Either ``local`` (Ultralytics in-process) or ``triton`` (Triton gRPC)."""

    kafka_broker: bool = False
    """Kafka mirroring of events / pipeline status is enabled."""

    clickhouse_analytics: bool = False
    """Long-range heatmap queries are routed to ClickHouse."""

    events_partition_maintenance: bool = True
    """Monthly events partition is auto-created in the background."""

    heatmap_mv_refresh: bool = True
    """``events_heatmap_daily`` MV is refreshed concurrently in the background."""

    client_bbox_overlay: bool = True
    """Frontend may render smooth, animated bounding boxes from the worker's
    per-frame detection metadata (``/ws/detections/{pipeline_id}``)."""

    data_export_worker: bool = True
    """API background task processes ``data_export_jobs`` queue."""

    data_integration: bool = True
    """API background task processes outbound integration deliveries queue."""

    integration_s3_media: bool = False
    """S3 presigned media delivery for integrations (``ENABLE_INTEGRATION_S3_MEDIA`` + bucket)."""

    sso_login: bool = False
    """OIDC SSO discover / callback login is enabled."""

    ai_studio: bool = True
    """AI Studio routes are enabled (``ENABLE_AI_STUDIO`` — backend FeatureFlag)."""

    face_recognition: bool = True
    """Face recognition features (``ENABLE_FACE_RECOGNITION``)."""

    training: bool = True
    """Model training jobs (``ENABLE_TRAINING``)."""

    sms_gateway: bool = False
    """Real SMS gateway configured (stub always off until ENABLE_SMS_GATEWAY=1)."""

    rbac_auth: bool = True
    """Authorization reads ``user_role_assignments`` (strict; no legacy fallback)."""

    pwa: bool = False
    """Installable PWA + Angular service worker registration (``ENABLE_PWA``)."""

    web_push: bool = False
    """Web Push permission UI / subscribe stub (``ENABLE_WEB_PUSH``; needs VAPID)."""

    vapid_public_key: str | None = None
    """Browser-side VAPID applicationServerKey (``VAPID_PUBLIC_KEY``). Never the private key."""

    access_token_expire_minutes: int = 30
    """JWT access token lifetime (minutes) — mirrors ``ACCESS_TOKEN_EXPIRE_MINUTES``."""

    refresh_token_enabled: bool = True
    """When true, login returns a refresh token and ``POST /auth/refresh`` is available."""

    default_session_idle_timeout_minutes: int = 15
    """Platform default idle logout when tenant has no ``session_policy`` override."""

    default_session_idle_warning_lead_minutes: int = 1
    """Minutes before idle timeout to show the warning dialog."""


def _apply_overrides(
    base: SystemFeaturesResponse, overrides: dict | None
) -> SystemFeaturesResponse:
    """Return ``base`` with whitelisted boolean ``overrides`` applied.

    Non-whitelisted keys and non-boolean values are ignored so a malformed or
    over-broad ``feature_overrides`` blob can never inject arbitrary fields or
    break the response shape."""
    if not overrides:
        return base
    applied = {
        key: value
        for key, value in overrides.items()
        if key in OVERRIDABLE_FEATURE_KEYS and isinstance(value, bool)
    }
    if not applied:
        return base
    return base.model_copy(update=applied)


def build_system_features() -> SystemFeaturesResponse:
    """Compute the environment-derived feature snapshot (no tenant overrides).

    Pure + synchronous so it can be unit-tested directly by toggling env vars;
    the HTTP endpoint wraps this and layers per-tenant overrides on top.
    """
    cfg = get_settings()
    return SystemFeaturesResponse(
        mediamtx_publish=_env_truthy("ENABLE_MEDIAMTX_PUBLISH", "0"),
        hw_decode=_env_truthy("ENABLE_HW_DECODE", "0"),
        inference_backend=(os.getenv("INFERENCE_BACKEND") or "local").strip().lower(),
        kafka_broker=_env_truthy("ENABLE_KAFKA_BROKER", "0"),
        clickhouse_analytics=_env_truthy("ENABLE_CLICKHOUSE_ANALYTICS", "0"),
        events_partition_maintenance=_env_truthy(
            "ENABLE_EVENTS_PARTITION_MAINTENANCE", "1"
        ),
        heatmap_mv_refresh=_env_truthy("ENABLE_HEATMAP_MV_REFRESH", "1"),
        client_bbox_overlay=_env_truthy("ENABLE_CLIENT_BBOX_OVERLAY", "1"),
        data_export_worker=_env_truthy("ENABLE_DATA_EXPORT_WORKER", "1"),
        data_integration=_env_truthy("ENABLE_DATA_INTEGRATION", "1"),
        integration_s3_media=_integration_s3_media_enabled(),
        sso_login=_env_truthy("ENABLE_SSO_LOGIN", "0"),
        ai_studio=_env_truthy("ENABLE_AI_STUDIO", "1"),
        face_recognition=_env_truthy("ENABLE_FACE_RECOGNITION", "1"),
        training=_env_truthy("ENABLE_TRAINING", "1"),
        sms_gateway=_env_truthy("ENABLE_SMS_GATEWAY", "0"),
        rbac_auth=_env_truthy("ENABLE_RBAC_AUTH", "1"),
        pwa=_env_truthy("ENABLE_PWA", "0"),
        web_push=_env_truthy("ENABLE_WEB_PUSH", "0"),
        vapid_public_key=(os.getenv("VAPID_PUBLIC_KEY") or "").strip() or None,
        access_token_expire_minutes=max(1, cfg.ACCESS_TOKEN_EXPIRE_MINUTES),
        refresh_token_enabled=_env_truthy("ENABLE_REFRESH_TOKEN", "1"),
        default_session_idle_timeout_minutes=max(
            5, min(480, cfg.SESSION_IDLE_TIMEOUT_MINUTES)
        ),
        default_session_idle_warning_lead_minutes=max(
            1, min(60, cfg.SESSION_IDLE_WARNING_LEAD_MINUTES)
        ),
    )


@router.get("/features", response_model=SystemFeaturesResponse)
async def get_system_features(
    db: DBSession,
    current_user: User | None = Depends(get_current_user_optional),
) -> SystemFeaturesResponse:
    """Return the live runtime feature flag snapshot.

    The values reflect the API process's view of the environment. The worker
    runs as a separate process and may read its own env vars, but in our
    docker-compose setup the same flags are propagated to both services so
    the snapshot is accurate for UX defaults.

    When the caller is authenticated, their tenant's
    ``Company.feature_overrides`` (whitelisted boolean keys only) are merged on
    top of the environment-derived values, letting a superadmin enable/disable
    tenant-facing features per company. Anonymous callers always receive the
    platform defaults.
    """

    base = build_system_features()

    if current_user is None or current_user.company_id is None:
        return base

    overrides = await db.scalar(
        select(Company.feature_overrides).where(Company.id == current_user.company_id)
    )
    return _apply_overrides(base, overrides)
