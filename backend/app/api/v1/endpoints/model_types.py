"""Phase 3.2 — ``GET /model-types`` endpoint.

Reflects the worker's inference-adapter registry so the frontend can build
``mat-select`` lists for model_type (in the pipeline cascade row, AI Model
dialog, Playground advanced settings) from one source of truth instead of
hard-coding the list in three places.

The endpoint is intentionally **unauthenticated** — it returns no tenant
data, just static metadata about which model architectures the platform
knows how to run. Front-end caching is fine.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/model-types", tags=["Model Types"])


class ModelTypeResponse(BaseModel):
    """Per-adapter descriptor surfaced to the UI."""

    code: str
    label: str
    file_extensions: list[str] = []
    default_config: dict[str, Any] = {}
    output_schema_version: int = 1
    description: str | None = None
    supports_batching: bool = True
    aliases: list[str] = []


@router.get("", response_model=list[ModelTypeResponse])
def list_model_types() -> list[ModelTypeResponse]:
    """Return every model_type the worker can run, with UI metadata.

    The list is derived from :mod:`worker.adapters` (see Phase 3.1). When the
    worker namespace can't be imported (e.g. API tests on a minimal env) we
    fall back to the legacy hard-coded set so the UI still functions.
    """
    try:
        from worker.adapters import (
            ADAPTERS,
            ensure_adapters_loaded,
            get_adapter_descriptors,
        )

        ensure_adapters_loaded()

        # Group aliases (model_type strings) by their adapter class so we can
        # report every accepted alias on each descriptor — e.g. the "yolov8"
        # descriptor accepts "yolov8", "yolo", "object_detection", etc.
        aliases_by_cls: dict[int, list[str]] = {}
        cls_by_id: dict[int, type] = {}
        for alias, cls in ADAPTERS.items():
            aliases_by_cls.setdefault(id(cls), []).append(alias)
            cls_by_id[id(cls)] = cls

        out: list[ModelTypeResponse] = []
        for d in get_adapter_descriptors():
            descriptor_aliases: list[str] = []
            for cls_id, cls in cls_by_id.items():
                if any(
                    getattr(x, "code", None) == d.code
                    for x in (getattr(cls, "descriptors", ()) or ())
                ):
                    descriptor_aliases.extend(aliases_by_cls.get(cls_id, []))
            out.append(
                ModelTypeResponse(
                    code=d.code,
                    label=d.label,
                    file_extensions=list(d.file_extensions),
                    default_config=dict(d.default_config),
                    output_schema_version=d.output_schema_version,
                    description=d.description,
                    supports_batching=d.supports_batching,
                    aliases=sorted(set(descriptor_aliases)),
                ),
            )
        return out
    except Exception:
        from app.utils.pipeline_ai_config import _LEGACY_ALLOWED_MODEL_TYPES

        return [
            ModelTypeResponse(code=t, label=t, aliases=[t])
            for t in sorted(_LEGACY_ALLOWED_MODEL_TYPES)
        ]
