"""Resolve writable media directories (Docker /app/* vs local / CI temp fallback)."""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

_ENV_DEFAULTS: dict[str, str] = {
    "SNAPSHOTS_DIR": "/app/snapshots",
    "CLIPS_DIR": "/app/clips",
    "PLAYGROUND_DIR": "/app/playground",
    "FLOOR_PLAN_DIR": "/app/floor_plans",
    "CAMERA_PREVIEW_DIR": "/app/camera_previews",
    "CAMERA_STREAMS_DIR": "/app/camera_streams",
    "MODEL_ARTIFACTS_DIR": "/app/model_artifacts",
    "DATASETS_DIR": "/app/datasets",
    "EXPORTS_DIR": "/app/exports",
    "COMPANY_LOGO_DIR": "/app/company_logos",
    "TENANT_SOUND_DIR": "/app/tenant_sounds",
    "USER_AVATAR_DIR": "/app/user_avatars",
}


def _mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def resolve_writable_dir(env_var: str) -> str:
    """Prefer explicit env, then container path, else a temp-dir fallback."""
    explicit = os.environ.get(env_var)
    if explicit:
        path = Path(explicit)
        _mkdir(path)
        return str(path)

    container = _ENV_DEFAULTS.get(env_var)
    if container:
        try:
            _mkdir(Path(container))
            return container
        except OSError:
            logger.debug(
                "Container path %s not writable for %s; using temp fallback",
                container,
                env_var,
            )

    leaf = Path(container or env_var).name
    fallback = Path(tempfile.gettempdir()) / "ai_vision" / leaf
    _mkdir(fallback)
    return str(fallback)


def media_directories() -> dict[str, str]:
    return {
        "snapshots": resolve_writable_dir("SNAPSHOTS_DIR"),
        "clips": resolve_writable_dir("CLIPS_DIR"),
        "playground": resolve_writable_dir("PLAYGROUND_DIR"),
        "floor_plans": resolve_writable_dir("FLOOR_PLAN_DIR"),
        "camera_previews": resolve_writable_dir("CAMERA_PREVIEW_DIR"),
        "camera_streams": resolve_writable_dir("CAMERA_STREAMS_DIR"),
        "model_artifacts": resolve_writable_dir("MODEL_ARTIFACTS_DIR"),
        "exports": resolve_writable_dir("EXPORTS_DIR"),
        "company_logos": resolve_writable_dir("COMPANY_LOGO_DIR"),
        "tenant_sounds": resolve_writable_dir("TENANT_SOUND_DIR"),
        "user_avatars": resolve_writable_dir("USER_AVATAR_DIR"),
    }
