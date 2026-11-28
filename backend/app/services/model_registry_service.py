"""Model registry facade over ``ai_models`` + ``ai_model_versions``.

Keeps a single source of truth for weight identity (sha256, storage_uri,
class_list, metrics, dataset_version_id) without inventing a parallel table.
Live MLflow wiring is out of scope — compose already ships an optional
``mlflow`` profile; point training jobs at it later.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.vision import AIModel, AIModelVersion
from app.schemas.model_registry_schema import (
    ModelRegistryEntry,
    ModelRegistryListResponse,
    ModelRegistryRegisterRequest,
)
from app.services import audit_service
from app.services.ai_model_versioning import file_sha256, file_size_bytes

logger = logging.getLogger(__name__)


def _probe_local_weight(
    file_path: str, known_sha: str | None
) -> tuple[str | None, int | None]:
    """Sync disk probe — call via ``asyncio.to_thread`` from async handlers."""
    if not os.path.isfile(file_path):
        return known_sha, None
    return known_sha or file_sha256(file_path), file_size_bytes(file_path)


def path_to_file_uri(path: str) -> str:
    """Convert a filesystem path to a ``file://`` URI (POSIX-style for Linux mounts)."""
    p = Path(path).expanduser()
    try:
        p = p.resolve()
    except OSError:
        p = Path(os.path.abspath(str(p)))
    return p.as_uri()


def file_uri_to_path(uri: str) -> str | None:
    """Best-effort ``file://`` → local path. Returns ``None`` for non-file schemes."""
    if not uri.startswith("file:"):
        return None
    parsed = urlparse(uri)
    # Windows file:///C:/... → /C:/... ; POSIX file:///app/... → /app/...
    path = unquote(parsed.path or "")
    if os.name == "nt" and path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]
    return path or None


def _entry_from_row(row: AIModelVersion, model: AIModel) -> ModelRegistryEntry:
    return ModelRegistryEntry(
        id=row.id,
        ai_model_id=row.ai_model_id,
        name=model.name,
        version=row.version_label or model.version,
        storage_uri=row.storage_uri,
        file_path=row.file_path,
        sha256=row.file_sha256,
        file_size_bytes=row.file_size_bytes,
        class_list=list(row.class_list) if isinstance(row.class_list, list) else None,
        metrics=dict(row.metrics) if isinstance(row.metrics, dict) else None,
        dataset_version_id=row.dataset_version_id,
        source=row.source,
        is_current=row.is_current,
        created_by=row.created_by_user_id,
        created_at=row.created_at,
        model_type=model.model_type,
    )


async def list_registry(
    db: AsyncSession,
    company_id: UUID,
    *,
    current_only: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> ModelRegistryListResponse:
    base = (
        select(AIModelVersion)
        .join(AIModel, AIModel.id == AIModelVersion.ai_model_id)
        .where(AIModel.company_id == company_id)
        .options(selectinload(AIModelVersion.ai_model))
    )
    if current_only:
        base = base.where(AIModelVersion.is_current.is_(True))

    count_q = (
        select(func.count())
        .select_from(AIModelVersion)
        .join(AIModel, AIModel.id == AIModelVersion.ai_model_id)
        .where(AIModel.company_id == company_id)
    )
    if current_only:
        count_q = count_q.where(AIModelVersion.is_current.is_(True))
    total = int((await db.execute(count_q)).scalar_one())

    rows = (
        (
            await db.execute(
                base.order_by(AIModelVersion.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )

    items = [_entry_from_row(r, r.ai_model) for r in rows]
    return ModelRegistryListResponse(items=items, total=total)


async def get_registry_entry(
    db: AsyncSession, company_id: UUID, version_id: UUID
) -> ModelRegistryEntry:
    row = await _get_version_for_company(db, company_id, version_id)
    return _entry_from_row(row, row.ai_model)


async def register_weight(
    db: AsyncSession,
    company_id: UUID,
    data: ModelRegistryRegisterRequest,
    *,
    created_by_user_id: UUID | None = None,
    actor: Any | None = None,
) -> ModelRegistryEntry:
    file_path = (data.file_path or "").strip() or None
    storage_uri = (data.storage_uri or "").strip() or None

    if not file_path and storage_uri and storage_uri.startswith("file://"):
        file_path = file_uri_to_path(storage_uri)
    if not storage_uri and file_path:
        storage_uri = path_to_file_uri(file_path)
    if not file_path:
        raise BadRequestException(
            detail="Provide file_path and/or a file:// storage_uri"
        )

    digest, size = await asyncio.to_thread(_probe_local_weight, file_path, data.sha256)

    model = await _resolve_or_create_model(
        db,
        company_id,
        data,
        file_path=file_path,
        activate=data.activate,
    )

    if data.activate:
        await db.execute(
            update(AIModelVersion)
            .where(AIModelVersion.ai_model_id == model.id)
            .values(is_current=False)
        )

    row = AIModelVersion(
        ai_model_id=model.id,
        version_label=data.version,
        file_path=file_path,
        file_sha256=digest,
        file_size_bytes=size,
        source=data.source or "registry",
        created_by_user_id=created_by_user_id,
        is_current=bool(data.activate),
        storage_uri=storage_uri,
        class_list=data.class_list,
        metrics=data.metrics,
        dataset_version_id=data.dataset_version_id,
    )
    db.add(row)

    if data.activate:
        model.file_path = file_path
        model.version = data.version
        if data.class_list is not None:
            cfg: dict[str, Any] = (
                dict(model.config) if isinstance(model.config, dict) else {}
            )
            cfg["classes"] = list(data.class_list)
            model.config = cfg

    await db.flush()
    await db.refresh(row)

    await audit_service.record(
        db,
        action="model_registry.register",
        resource_type="ai_model_version",
        resource_id=str(row.id),
        company_id=company_id,
        actor=actor,
        detail={
            "name": model.name,
            "version": data.version,
            "sha256": digest,
            "storage_uri": storage_uri,
            "activated": bool(data.activate),
        },
    )

    # Optional dual-write to shared ai-core registry (best-effort; Postgres stays SoT).
    try:
        from app.services import ai_core_registry

        if ai_core_registry.ai_core_registry_enabled():
            remote = await ai_core_registry.sync_weight(
                company_id=company_id,
                name=model.name,
                version=data.version,
                file_path=file_path,
                storage_uri=storage_uri,
                sha256=digest,
                class_list=data.class_list,
                metrics=data.metrics,
                activate=bool(data.activate),
            )
            if remote is not None:
                logger.info(
                    "ai-core registry synced %s@%s (key=%s)",
                    model.name,
                    data.version,
                    remote.get("modelKey"),
                )
    except Exception:  # noqa: BLE001
        logger.warning("ai-core registry sync after register failed", exc_info=True)

    # Reload relationship for response mapping
    await db.refresh(model)
    row.ai_model = model
    return _entry_from_row(row, model)


async def activate_version(
    db: AsyncSession,
    company_id: UUID,
    version_id: UUID,
    *,
    actor: Any | None = None,
) -> ModelRegistryEntry:
    row = await _get_version_for_company(db, company_id, version_id)
    model = row.ai_model

    await db.execute(
        update(AIModelVersion)
        .where(AIModelVersion.ai_model_id == model.id)
        .values(is_current=False)
    )
    row.is_current = True
    model.file_path = row.file_path
    if row.version_label:
        model.version = row.version_label
    if isinstance(row.class_list, list):
        cfg: dict[str, Any] = (
            dict(model.config) if isinstance(model.config, dict) else {}
        )
        cfg["classes"] = list(row.class_list)
        model.config = cfg

    await db.flush()
    await db.refresh(row)

    await audit_service.record(
        db,
        action="model_registry.activate",
        resource_type="ai_model_version",
        resource_id=str(row.id),
        company_id=company_id,
        actor=actor,
        detail={
            "name": model.name,
            "version": row.version_label,
            "file_path": row.file_path,
        },
    )

    try:
        from app.services import ai_core_registry

        if ai_core_registry.ai_core_registry_enabled() and row.version_label:
            classes = (
                list(row.class_list) if isinstance(row.class_list, list) else None
            )
            await ai_core_registry.sync_activate(
                company_id=company_id,
                name=model.name,
                version=row.version_label,
                file_path=row.file_path,
                storage_uri=row.storage_uri,
                sha256=row.file_sha256,
                class_list=classes,
            )
    except Exception:  # noqa: BLE001
        logger.warning("ai-core registry sync after activate failed", exc_info=True)

    return _entry_from_row(row, model)


async def _get_version_for_company(
    db: AsyncSession, company_id: UUID, version_id: UUID
) -> AIModelVersion:
    result = await db.execute(
        select(AIModelVersion)
        .join(AIModel, AIModel.id == AIModelVersion.ai_model_id)
        .where(
            AIModelVersion.id == version_id,
            AIModel.company_id == company_id,
        )
        .options(selectinload(AIModelVersion.ai_model))
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Model registry entry not found")
    return row


async def _resolve_or_create_model(
    db: AsyncSession,
    company_id: UUID,
    data: ModelRegistryRegisterRequest,
    *,
    file_path: str,
    activate: bool,
) -> AIModel:
    if data.ai_model_id is not None:
        result = await db.execute(
            select(AIModel).where(
                AIModel.id == data.ai_model_id,
                AIModel.company_id == company_id,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            raise NotFoundException(detail="AI model not found for this company")
        return model

    result = await db.execute(
        select(AIModel).where(
            AIModel.company_id == company_id,
            AIModel.name == data.name,
        )
    )
    model = result.scalar_one_or_none()
    if model is not None:
        return model

    model = AIModel(
        company_id=company_id,
        name=data.name,
        model_type=data.model_type,
        algorithm_code=data.algorithm_code,
        file_path=file_path if activate else None,
        version=data.version if activate else None,
        config={"classes": list(data.class_list)} if data.class_list else {},
        is_active=True,
    )
    db.add(model)
    await db.flush()
    return model
