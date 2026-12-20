"""Optional cutover to ai-core-service model-registry (apps/registry :8091).

Postgres ``ai_models`` / ``ai_model_versions`` remain the tenant catalog SoT.
When ``AI_CORE_REGISTRY_URL`` (or ``AI_CORE_MGMT_URL`` → ``/v1/core/registry``)
+ ``AI_CORE_API_KEY`` are both set, register / activate also dual-write weight
metadata (+ artifact bytes when on disk under ``MODELS_DIR``) to the shared
registry. Remote failures are logged and ignored so tenant ops stay up.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
from uuid import UUID

import httpx

from app.core.config import get_settings
from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None

# Path-segment charset (same as model-key sanitizer; no slashes / ``..``).
# Versions stay ≤80 (API schema); model keys need headroom for ``ivap_{uuid}_{name}``.
_SAFE_PATH_CHARSET = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_VERSION_MAX_LEN = 80
_MODEL_KEY_MAX_LEN = 200


def ai_core_registry_enabled() -> bool:
    return bool(resolve_ai_core_process_url("registry") and ai_core_api_key())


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


def sanitize_registry_label(
    value: str | None,
    *,
    field: str = "label",
    max_len: int | None = None,
) -> str | None:
    """Allowlist a registry path segment (version / model_key).

    Rejects empty values, overlong labels, path separators, and ``..`` traversal.
    Returns ``None`` when unsafe so callers can skip privileged remote calls.
    """
    raw = (value or "").strip()
    if not raw:
        return None
    limit = max_len
    if limit is None:
        limit = _MODEL_KEY_MAX_LEN if field == "model_key" else _VERSION_MAX_LEN
    if len(raw) > limit:
        logger.warning("rejecting unsafe ai-core registry %s (length)", field)
        return None
    if ".." in raw or "/" in raw or "\\" in raw or "\x00" in raw:
        logger.warning(
            "rejecting unsafe ai-core registry %s (traversal/separator)", field
        )
        return None
    if not _SAFE_PATH_CHARSET.match(raw):
        logger.warning("rejecting unsafe ai-core registry %s (charset)", field)
        return None
    return raw


def _models_dir_root() -> Path | None:
    root = (get_settings().MODELS_DIR or "").strip()
    if not root:
        return None
    try:
        return Path(root).expanduser().resolve()
    except OSError:
        return Path(os.path.abspath(root))


def _coerce_local_path(file_path: str | None) -> str | None:
    """Normalize ``file_path`` or a ``file://`` URI to a local filesystem path."""
    raw = (file_path or "").strip()
    if not raw:
        return None
    if raw.startswith("file:"):
        parsed = urlparse(raw)
        path = unquote(parsed.path or "")
        if os.name == "nt" and path.startswith("/") and len(path) > 2 and path[2] == ":":
            path = path[1:]
        return path or None
    return raw


def confined_weight_path(file_path: str | None) -> Path | None:
    """Return a readable weight path only when it resolves under ``MODELS_DIR``.

    Prevents dual-write from POSTing arbitrary host files the API process can
    read (cross-tenant weights, env material, etc.) to the shared registry.
    """
    local = _coerce_local_path(file_path)
    if not local:
        return None
    root = _models_dir_root()
    if root is None:
        logger.warning("MODELS_DIR unset; refusing ai-core weight upload")
        return None
    try:
        resolved = Path(local).expanduser().resolve()
    except OSError:
        return None
    if not resolved.is_file():
        return None
    try:
        resolved.relative_to(root)
    except ValueError:
        logger.warning(
            "refusing ai-core weight upload outside MODELS_DIR (%s not under %s)",
            resolved,
            root,
        )
        return None
    return resolved


async def _client_or_raise() -> httpx.AsyncClient:
    global _client
    settings = get_settings()
    url = resolve_ai_core_process_url("registry")
    key = ai_core_api_key()
    if not url or not key:
        raise RuntimeError(
            "AI_CORE_REGISTRY_URL (or AI_CORE_MGMT_URL) / AI_CORE_API_KEY not configured"
        )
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
    safe_key = sanitize_registry_label(model_key, field="model_key")
    if safe_key is None:
        return None
    try:
        client = await _client_or_raise()
        resp = await client.get(f"/v1/models/{safe_key}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core registry get(%s) failed: %s", safe_key, exc)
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
    """POST /v1/models/register (multipart when a confined local weight exists, else JSON)."""
    if not ai_core_registry_enabled():
        return None
    safe_key = sanitize_registry_label(model_key, field="model_key")
    safe_version = sanitize_registry_label(version, field="version")
    if safe_key is None or safe_version is None:
        return None
    try:
        client = await _client_or_raise()
        weight = confined_weight_path(file_path)
        use_multipart = bool(weight is not None and metrics is None)

        if use_multipart:
            import json

            assert weight is not None
            data: dict[str, str] = {
                "modelKey": safe_key,
                "version": safe_version,
                "activate": "true" if activate else "false",
            }
            if storage_uri:
                data["storageUri"] = storage_uri
            if sha256:
                data["sha256"] = sha256
            if class_list is not None:
                data["classList"] = json.dumps(list(class_list))
            raw = weight.read_bytes()
            files = {
                "file": (weight.name, raw, "application/octet-stream"),
            }
            resp = await client.post("/v1/models/register", data=data, files=files)
        else:
            body: dict[str, Any] = {
                "modelKey": safe_key,
                "version": safe_version,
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
            if weight is not None:
                import base64

                body["artifactBase64"] = base64.b64encode(
                    weight.read_bytes()
                ).decode("ascii")
            resp = await client.post("/v1/models/register", json=body)

        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry register(%s@%s) failed; keeping local SoT: %s",
            safe_key,
            safe_version,
            exc,
        )
        return None


async def activate_model_version(model_key: str, version: str) -> dict[str, Any] | None:
    if not ai_core_registry_enabled():
        return None
    safe_key = sanitize_registry_label(model_key, field="model_key")
    safe_version = sanitize_registry_label(version, field="version")
    if safe_key is None or safe_version is None:
        return None
    try:
        client = await _client_or_raise()
        resp = await client.post(
            f"/v1/models/{safe_key}/versions/{safe_version}/activate"
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry activate(%s@%s) failed: %s",
            safe_key,
            safe_version,
            exc,
        )
        return None


async def download_artifact(model_key: str, version: str) -> bytes | None:
    if not ai_core_registry_enabled():
        return None
    safe_key = sanitize_registry_label(model_key, field="model_key")
    safe_version = sanitize_registry_label(version, field="version")
    if safe_key is None or safe_version is None:
        return None
    try:
        client = await _client_or_raise()
        resp = await client.get(
            f"/v1/models/{safe_key}/versions/{safe_version}/artifact"
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.content
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry artifact(%s@%s) failed: %s",
            safe_key,
            safe_version,
            exc,
        )
        return None


async def stage_dataset_zip(zip_bytes: bytes) -> str | None:
    """POST a YOLO zip to ``/v1/datasets/stage`` and return ``datasetUri``."""
    if not ai_core_registry_enabled() or not zip_bytes:
        return None
    try:
        client = await _client_or_raise()
        resp = await client.post(
            "/v1/datasets/stage",
            files={"file": ("dataset.zip", zip_bytes, "application/zip")},
        )
        resp.raise_for_status()
        uri = str((resp.json() or {}).get("datasetUri") or "").strip()
        return uri or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("ai-core dataset stage failed: %s", exc)
        return None


async def compare_model_versions(
    model_key: str,
    candidate: str,
    *,
    baseline: str | None = None,
    dataset_uri: str | None = None,
    metric: str = "mAP50-95",
    poll_seconds: float = 90.0,
) -> dict[str, Any] | None:
    """POST ``/v1/models/{key}/compare`` and poll until the job finishes."""
    if not ai_core_registry_enabled():
        return None
    safe_key = sanitize_registry_label(model_key, field="model_key")
    safe_candidate = sanitize_registry_label(candidate, field="version")
    safe_baseline = (
        sanitize_registry_label(baseline, field="version") if baseline else None
    )
    if safe_key is None or safe_candidate is None:
        return None
    if baseline and safe_baseline is None:
        return None
    body: dict[str, Any] = {
        "candidate": safe_candidate,
        "metric": metric if metric in {"mAP50-95", "mAP50"} else "mAP50-95",
    }
    if safe_baseline:
        body["baseline"] = safe_baseline
    if dataset_uri:
        body["datasetUri"] = dataset_uri
    try:
        import asyncio

        client = await _client_or_raise()
        created = await client.post(f"/v1/models/{safe_key}/compare", json=body)
        created.raise_for_status()
        row = created.json() or {}
        compare_id = str(row.get("compareId") or "").strip()
        status = str(row.get("status") or "")
        if status in {"completed", "failed"} or not compare_id:
            return row
        deadline = asyncio.get_running_loop().time() + max(1.0, float(poll_seconds))
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(1.0)
            polled = await client.get(
                f"/v1/models/{safe_key}/compare/{compare_id}"
            )
            polled.raise_for_status()
            row = polled.json() or {}
            if str(row.get("status") or "") in {"completed", "failed"}:
                return row
        row["status"] = row.get("status") or "running"
        return row
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "ai-core registry compare(%s %s vs %s) failed: %s",
            safe_key,
            safe_candidate,
            safe_baseline,
            exc,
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
