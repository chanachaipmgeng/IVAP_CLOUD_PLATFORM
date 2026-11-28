"""Optional cutover to ai-core-service model-registry (apps/registry :8091).

Postgres ``ai_models`` / ``ai_model_versions`` remain the tenant catalog SoT.
When ``AI_CORE_REGISTRY_URL`` + ``AI_CORE_API_KEY`` are both set, register /
activate also dual-write weight metadata (+ artifact bytes when on disk) to the
shared registry. Remote failures are logged and ignored so tenant ops stay up.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None


def ai_core_registry_enabled() -> bool:
    settings = get_settings()
    return bool(
        (settings.AI_CORE_REGISTRY_URL or "").strip()
        and (settings.AI_CORE_API_KEY or "").strip()
    )


def reset_ai_core_registry_client() -> None:
    """Drop the cached httpx client (tests / settings reload)."""
    global _client
    _client = None
    get_settings.cache_clear()


def ai_core_model_key(company_id: UUID | str, name: str) -> str:
    """Stable shared-registry key — prefixes tenant id without sending RBAC to core."""
    safe = "".join(
        c if (c.isalnum() or c in "-_.") else "_" for c in (name or "").strip()
    )[:120] or "model"
    return f"ivap_{company_id}_{safe}"


async def _client_or_raise() -> httpx.AsyncClient:
    global _client
    settings = get_settings()
    url = (settings.AI_CORE_REGISTRY_URL or "").strip().rstrip("/")
    key = (settings.AI_CORE_API_KEY or "").strip()
    if not url or not key:
        raise RuntimeError("AI_CORE_REGISTRY_URL / AI_CORE_API_KEY not configured")
    if _client is None:
        timeout = float(settings.AI_CORE_REGISTRY_TIMEOUT_SECONDS or 120.0)
        _client = httpx.AsyncClient(
            base_url=url,
            timeout=httpx.Timeout(timeout, connect=10.0),
            headers={"X-API-Key": key},
        )
    return _client


async def list_models() -> dict[str, Any] | None:
    if not ai_core_registry_enabled():
        return None
    try:
        client = await _client_or_raise()
        resp = await client.get("/v1/models")
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core registry list failed: %s", exc)
        return None


async def get_model(model_key: str) -> dict[str, Any] | None:
    if not ai_core_registry_enabled():
        return None
    try:
        client = await _client_or_raise()
        resp = await client.get(f"/v1/models/{model_key}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core registry get(%s) failed: %s", model_key, exc)
        return None


async def register_model(
    *,
    model_key: str,
    version: str,
    file_path: str | None = None,
    storage_uri: str | None = None,
    sha256: str | None = None,
    class_list: list[str] | None = None,
    metrics: dict[str, Any] | None = None,
    activate: bool = False,
) -> dict[str, Any] | None:
    """POST /v1/models/register (multipart when a local weight exists, else JSON)."""
    if not ai_core_registry_enabled():
        return None
    try:
        client = await _client_or_raise()
        path = (file_path or "").strip()
        use_multipart = bool(path and os.path.isfile(path) and metrics is None)

        if use_multipart:
            import json

            data: dict[str, str] = {
                "modelKey": model_key,
                "version": version,
                "activate": "true" if activate else "false",
            }
            if storage_uri:
                data["storageUri"] = storage_uri
            if sha256:
                data["sha256"] = sha256
            if class_list is not None:
                data["classList"] = json.dumps(list(class_list))
            raw = Path(path).read_bytes()
            files = {
                "file": (Path(path).name, raw, "application/octet-stream"),
            }
            resp = await client.post("/v1/models/register", data=data, files=files)
        else:
            body: dict[str, Any] = {
                "modelKey": model_key,
                "version": version,
                "activate": bool(activate),
            }
            if storage_uri:
                body["storageUri"] = storage_uri
            if sha256:
                body["sha256"] = sha256
            if class_list is not None:
                body["classList"] = list(class_list)
            if metrics is not None:
                body["metrics"] = metrics
            if path and os.path.isfile(path):
                import base64

                body["artifactBase64"] = base64.b64encode(
                    Path(path).read_bytes()
                ).decode("ascii")
            resp = await client.post("/v1/models/register", json=body)

        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry register(%s@%s) failed; keeping local SoT: %s",
            model_key,
            version,
            exc,
        )
        return None


async def activate_model_version(model_key: str, version: str) -> dict[str, Any] | None:
    if not ai_core_registry_enabled():
        return None
    try:
        client = await _client_or_raise()
        resp = await client.post(
            f"/v1/models/{model_key}/versions/{version}/activate"
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry activate(%s@%s) failed: %s", model_key, version, exc
        )
        return None


async def download_artifact(model_key: str, version: str) -> bytes | None:
    if not ai_core_registry_enabled():
        return None
    try:
        client = await _client_or_raise()
        resp = await client.get(
            f"/v1/models/{model_key}/versions/{version}/artifact"
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.content
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry artifact(%s@%s) failed: %s", model_key, version, exc
        )
        return None


async def sync_weight(
    *,
    company_id: UUID | str,
    name: str,
    version: str,
    file_path: str | None = None,
    storage_uri: str | None = None,
    sha256: str | None = None,
    class_list: list[str] | None = None,
    metrics: dict[str, Any] | None = None,
    activate: bool = False,
) -> dict[str, Any] | None:
    """Dual-write helper used by model_registry_service / AI Studio promote."""
    if not ai_core_registry_enabled():
        return None
    key = ai_core_model_key(company_id, name)
    return await register_model(
        model_key=key,
        version=version,
        file_path=file_path,
        storage_uri=storage_uri,
        sha256=sha256,
        class_list=class_list,
        metrics=metrics,
        activate=activate,
    )


async def sync_activate(
    *,
    company_id: UUID | str,
    name: str,
    version: str,
    file_path: str | None = None,
    storage_uri: str | None = None,
    sha256: str | None = None,
    class_list: list[str] | None = None,
) -> dict[str, Any] | None:
    """Activate remotely; if missing, register+activate from local weight."""
    if not ai_core_registry_enabled():
        return None
    key = ai_core_model_key(company_id, name)
    activated = await activate_model_version(key, version)
    if activated is not None:
        return activated
    return await register_model(
        model_key=key,
        version=version,
        file_path=file_path,
        storage_uri=storage_uri,
        sha256=sha256,
        class_list=class_list,
        activate=True,
    )
