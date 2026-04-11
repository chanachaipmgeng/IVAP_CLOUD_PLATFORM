"""
Feature flags – simple env-based toggle system.

Each flag is read from an environment variable at startup.  Use the
``require_flag`` decorator to gate endpoints behind a flag.
"""

import logging
import os
from enum import Enum
from functools import wraps
from typing import Callable, Dict

from fastapi import HTTPException

logger = logging.getLogger(__name__)


class FeatureFlag(str, Enum):
    ENABLE_FACE_RECOGNITION = "ENABLE_FACE_RECOGNITION"
    ENABLE_AI_STUDIO = "ENABLE_AI_STUDIO"
    ENABLE_VIDEO_ANALYTICS = "ENABLE_VIDEO_ANALYTICS"
    ENABLE_LINE_NOTIFY = "ENABLE_LINE_NOTIFY"
    ENABLE_WEBHOOK = "ENABLE_WEBHOOK"
    ENABLE_TRAINING = "ENABLE_TRAINING"


class FeatureFlagsService:
    def __init__(self) -> None:
        self._flags: Dict[str, bool] = {}
        self._load()

    def _load(self) -> None:
        for flag in FeatureFlag:
            self._flags[flag.value] = os.getenv(flag.value, "true").lower() in (
                "true", "1", "yes", "on",
            )
        logger.info("Loaded %d feature flags", len(self._flags))

    def is_enabled(self, flag: FeatureFlag) -> bool:
        return self._flags.get(flag.value, False)

    def set_flag(self, flag: FeatureFlag, enabled: bool) -> None:
        self._flags[flag.value] = enabled

    def all_flags(self) -> Dict[str, bool]:
        return self._flags.copy()

    def require_flag(self, flag: FeatureFlag) -> Callable:
        """Decorator that returns 403 when *flag* is disabled."""
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def wrapper(*args, **kwargs):
                if not self.is_enabled(flag):
                    raise HTTPException(status_code=403, detail=f"Feature {flag.value} is disabled")
                return await func(*args, **kwargs)
            return wrapper
        return decorator


feature_flags = FeatureFlagsService()
