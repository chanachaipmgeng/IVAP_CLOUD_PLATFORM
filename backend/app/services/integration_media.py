"""Integration media delivery — local files, HTTP multipart, S3 presigned URLs."""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
from dataclasses import dataclass
from typing import Any

from app.models.event import Event
from app.models.integration import IntegrationEndpoint
from app.utils.event_media import clip_disk_path, snapshot_disk_path

logger = logging.getLogger(__name__)

ALLOWED_MEDIA_DELIVERY_MODES = frozenset({"url", "http_multipart", "s3_presigned"})
_S3_KEY_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class MediaAttachment:
    field_name: str
    file_path: str
    filename: str
    content_type: str


def s3_media_enabled() -> bool:
    if os.environ.get("ENABLE_INTEGRATION_S3_MEDIA", "0") not in (
        "1",
        "true",
        "yes",
        "on",
    ):
        return False
    return bool(os.environ.get("INTEGRATION_S3_BUCKET", "").strip())


def normalize_media_delivery_mode(value: str | None) -> str:
    mode = (value or "url").strip().lower()
    if mode not in ALLOWED_MEDIA_DELIVERY_MODES:
        raise ValueError(f"Unsupported media_delivery_mode: {value!r}")
    return mode


def validate_media_delivery_for_transport(
    transport_type: str,
    media_delivery_mode: str,
    *,
    batch_enabled: bool = False,
) -> None:
    tt = (transport_type or "http_webhook").strip().lower()
    mode = normalize_media_delivery_mode(media_delivery_mode)
    if mode == "http_multipart" and tt != "http_webhook":
        raise ValueError(
            "http_multipart media delivery requires http_webhook transport"
        )
    if mode == "s3_presigned" and not s3_media_enabled():
        raise ValueError(
            "s3_presigned media delivery requires ENABLE_INTEGRATION_S3_MEDIA=1 and INTEGRATION_S3_BUCKET"
        )
    if mode == "http_multipart" and batch_enabled:
        raise ValueError("http_multipart is not compatible with batch delivery")


def collect_media_attachments(event: Event) -> list[MediaAttachment]:
    attachments: list[MediaAttachment] = []
    snap_path = snapshot_disk_path(getattr(event, "snapshot_url", None))
    if snap_path and os.path.isfile(snap_path):
        attachments.append(
            MediaAttachment(
                field_name="snapshot",
                file_path=snap_path,
                filename=os.path.basename(snap_path),
                content_type="image/jpeg",
            )
        )
    clip_path = clip_disk_path(getattr(event, "clip_url", None))
    if clip_path and os.path.isfile(clip_path):
        attachments.append(
            MediaAttachment(
                field_name="clip",
                file_path=clip_path,
                filename=os.path.basename(clip_path),
                content_type="video/mp4",
            )
        )
    return attachments


def _public_media_urls(event: Event) -> dict[str, str | None]:
    base = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")

    def resolve(url: str | None) -> str | None:
        if not url:
            return None
        text = url.strip()
        if not text:
            return None
        if text.startswith("http://") or text.startswith("https://"):
            return text
        if text.startswith("/"):
            return f"{base}{text}"
        return text

    return {
        "snapshot": resolve(getattr(event, "snapshot_url", None)),
        "clip": resolve(getattr(event, "clip_url", None)),
    }


def _replace_string_values(obj: Any, replacements: dict[str, str]) -> Any:
    if isinstance(obj, dict):
        return {k: _replace_string_values(v, replacements) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_replace_string_values(v, replacements) for v in obj]
    if isinstance(obj, str):
        return replacements.get(obj, obj)
    return obj


def _s3_object_key(event: Event, attachment: MediaAttachment) -> str:
    prefix = (
        os.environ.get("INTEGRATION_S3_KEY_PREFIX", "ivap/integrations")
        .strip()
        .strip("/")
    )
    company_id = str(getattr(event, "company_id", "unknown"))
    event_id = str(getattr(event, "id", "unknown"))
    safe_name = _S3_KEY_SAFE.sub("_", attachment.filename) or attachment.field_name
    return f"{prefix}/{company_id}/{event_id}/{attachment.field_name}_{safe_name}"


def _presign_ttl_seconds() -> int:
    raw = os.environ.get("INTEGRATION_S3_PRESIGN_TTL_SECONDS", "86400")
    try:
        return max(60, min(604800, int(raw)))
    except ValueError:
        return 86400


def _upload_and_presign_sync(local_path: str, object_key: str) -> str:
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError as exc:
        raise RuntimeError("boto3 is required for S3 media delivery") from exc

    bucket = os.environ.get("INTEGRATION_S3_BUCKET", "").strip()
    if not bucket:
        raise RuntimeError("INTEGRATION_S3_BUCKET is not configured")

    client_kwargs: dict[str, Any] = {}
    endpoint = os.environ.get("INTEGRATION_S3_ENDPOINT", "").strip()
    if endpoint:
        client_kwargs["endpoint_url"] = endpoint
    region = os.environ.get(
        "AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    )
    client = boto3.client("s3", region_name=region, **client_kwargs)

    extra_args: dict[str, str] = {}
    acl = os.environ.get("INTEGRATION_S3_UPLOAD_ACL", "").strip()
    if acl:
        extra_args["ACL"] = acl

    try:
        client.upload_file(local_path, bucket, object_key, ExtraArgs=extra_args or None)
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": object_key},
            ExpiresIn=_presign_ttl_seconds(),
        )
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"S3 upload failed: {exc}") from exc


async def upload_presigned_url(local_path: str, object_key: str) -> str:
    return await asyncio.to_thread(_upload_and_presign_sync, local_path, object_key)


async def apply_s3_presigned_media(
    outbound: dict,
    event: Event,
    attachments: list[MediaAttachment],
) -> dict:
    if not attachments:
        return outbound
    public_urls = _public_media_urls(event)
    replacements: dict[str, str] = {}
    for attachment in attachments:
        presigned = await upload_presigned_url(
            attachment.file_path, _s3_object_key(event, attachment)
        )
        public = public_urls.get(attachment.field_name)
        if public:
            replacements[public] = presigned
        raw_attr = "snapshot_url" if attachment.field_name == "snapshot" else "clip_url"
        raw_url = getattr(event, raw_attr, None)
        if isinstance(raw_url, str) and raw_url.strip():
            replacements[raw_url.strip()] = presigned
    if not replacements:
        return outbound
    return _replace_string_values(copy.deepcopy(outbound), replacements)


async def prepare_outbound_media(
    event: Event,
    endpoint: IntegrationEndpoint,
    outbound: dict,
) -> tuple[dict, list[MediaAttachment]]:
    """Return payload ready for transport plus optional multipart file attachments."""
    mode = normalize_media_delivery_mode(
        getattr(endpoint, "media_delivery_mode", "url")
    )
    attachments = collect_media_attachments(event)
    if mode == "url":
        return outbound, []
    if mode == "http_multipart":
        return outbound, attachments
    if mode == "s3_presigned":
        updated = await apply_s3_presigned_media(outbound, event, attachments)
        return updated, []
    return outbound, []
