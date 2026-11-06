"""
Feature flags – env-based toggle system for **backend** gates.

Frontend capability discovery uses ``GET /system/features``
(``app.api.v1.endpoints.system_features``) which is the canonical runtime
snapshot (including per-tenant overrides). This module remains for
``require_flag`` / ``is_enabled`` on API dependencies and the superadmin
debug toggle endpoints — keep env var names aligned with SystemFeatures.
"""

import logging
import os
from collections.abc import Callable
from enum import Enum
from functools import wraps

from fastapi import HTTPException

logger = logging.getLogger(__name__)


class FeatureFlag(str, Enum):
    #: Mirrors SystemFeatures ``ai_studio`` / ``ENABLE_AI_STUDIO``.
    ENABLE_AI_STUDIO = "ENABLE_AI_STUDIO"
    ENABLE_FACE_RECOGNITION = "ENABLE_FACE_RECOGNITION"
    ENABLE_VIDEO_ANALYTICS = "ENABLE_VIDEO_ANALYTICS"
    ENABLE_LINE_NOTIFY = "ENABLE_LINE_NOTIFY"
    ENABLE_WEBHOOK = "ENABLE_WEBHOOK"
    ENABLE_TRAINING = "ENABLE_TRAINING"


class FeatureFlagsService:
    def __init__(self) -> None:
        self._flags: dict[str, bool] = {}
        self._load()

    def _load(self) -> None:
        for flag in FeatureFlag:
            self._flags[flag.value] = os.getenv(flag.value, "true").lower() in (
                "true",
                "1",
                "yes",
                "on",
            )
        logger.info("Loaded %d feature flags", len(self._flags))

    def is_enabled(self, flag: FeatureFlag) -> bool:
        return self._flags.get(flag.value, False)

    def set_flag(self, flag: FeatureFlag, enabled: bool) -> None:
        self._flags[flag.value] = enabled

    def all_flags(self) -> dict[str, bool]:
        return self._flags.copy()

    def require_flag(self, flag: FeatureFlag) -> Callable:
        """Decorator that returns 403 when *flag* is disabled."""

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def wrapper(*args, **kwargs):
                if not self.is_enabled(flag):
                    raise HTTPException(
                        status_code=403, detail=f"Feature {flag.value} is disabled"
                    )
                return await func(*args, **kwargs)

            return wrapper

        return decorator


feature_flags = FeatureFlagsService()
