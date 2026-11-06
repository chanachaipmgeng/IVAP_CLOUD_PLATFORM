import os

from pydantic import BaseModel

from app.core.platform_models import PLATFORM_MODEL_CATALOG


class PlatformModelHealthItem(BaseModel):
    catalog_key: str
    name: str
    file_path: str
    exists: bool


class PlatformModelHealthSummary(BaseModel):
    all_healthy: bool
    models: list[PlatformModelHealthItem]


def check_platform_models_health() -> PlatformModelHealthSummary:
    """Check if the physical weight files for platform starter models exist on disk."""
    items = []
    all_healthy = True

    for model_def in PLATFORM_MODEL_CATALOG:
        path = model_def["file_path"]
        exists = os.path.exists(path) if path else False

        # If the path starts with /app/models_store/ and we are running locally on Windows, it will return False.
        # But this is a health check for the server environment (Docker), where /app/models_store/ exists.

        if not exists:
            all_healthy = False

        items.append(
            PlatformModelHealthItem(
                catalog_key=model_def["key"],
                name=model_def["name"],
                file_path=path or "",
                exists=exists,
            )
        )

    return PlatformModelHealthSummary(all_healthy=all_healthy, models=items)
