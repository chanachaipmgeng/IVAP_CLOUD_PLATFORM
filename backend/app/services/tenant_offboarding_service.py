"""Tenant offboarding: delete every media file a company owns on disk.

Deleting the ``companies`` row cascades all DB rows (FK ``ON DELETE CASCADE``),
but the blobs on the media volumes are never touched by the database — this is
what closes that gap, so an offboarding leaves nothing on disk (PDPA erasure).

Media is company-scoped two ways:

* **per-company subtrees** — ``CAMERA_STREAMS_DIR/{company_id}/`` and
  ``EXPORTS_DIR/{company_id}/`` — deleted wholesale.
* **flat, uuid-named files referenced by a URL column** — snapshots, clips,
  recordings, camera previews, floor plans, the company logo, custom tenant
  sounds, and user avatars — collected from that company's rows, then deleted.

Model artifacts (``ai_models`` / ``ai_model_versions``) are **out of scope**:
they live under a shared ``MODELS_DIR`` alongside platform models, so deleting
by tenant there risks platform assets — handle those separately if needed.

The manifest is gathered from the DB **before** any row is removed, so the
service works whether or not the caller also drops the company row afterwards.
"""

from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.tenant import Company, Location
from app.models.user import User
from app.models.vision import Camera, VideoRecording
from app.services import audit_service
from app.utils.event_media import clip_disk_path, snapshot_disk_path
from app.utils.runtime_paths import resolve_writable_dir
from app.utils.snapshot_thumbnails import thumbnail_disk_path_for_snapshot

logger = logging.getLogger(__name__)


def _flat_disk_path(url: str | None, prefix: str, env_var: str) -> str | None:
    """Map a ``/{prefix}/{name}`` public URL to its file on disk.

    Rejects anything with a path separator or ``..`` in the name so a poisoned
    URL column can never escape the media directory.
    """
    if not url or not url.startswith(f"/{prefix}/"):
        return None
    name = url[len(f"/{prefix}/") :]
    if "/" in name or "\\" in name or ".." in name:
        return None
    return os.path.join(resolve_writable_dir(env_var), name)


@dataclass
class MediaManifest:
    """What ``purge_tenant_media`` would (or did) remove, per category."""

    company_id: UUID
    files: dict[str, list[str]] = field(default_factory=dict)
    trees: dict[str, str] = field(default_factory=dict)

    def add_file(self, category: str, path: str | None) -> None:
        if path and os.path.isfile(path):
            self.files.setdefault(category, []).append(path)

    def add_tree(self, category: str, path: str) -> None:
        if os.path.isdir(path):
            self.trees[category] = path

    def total_files(self) -> int:
        tree_files = 0
        for tree in self.trees.values():
            for _root, _dirs, names in os.walk(tree):
                tree_files += len(names)
        return sum(len(v) for v in self.files.values()) + tree_files

    def total_bytes(self) -> int:
        total = 0
        for paths in self.files.values():
            for p in paths:
                try:
                    total += os.path.getsize(p)
                except OSError:
                    pass
        for tree in self.trees.values():
            for root, _dirs, names in os.walk(tree):
                for n in names:
                    try:
                        total += os.path.getsize(os.path.join(root, n))
                    except OSError:
                        pass
        return total

    def counts(self) -> dict[str, int]:
        out = {cat: len(paths) for cat, paths in self.files.items()}
        for cat, tree in self.trees.items():
            n = 0
            for _root, _dirs, names in os.walk(tree):
                n += len(names)
            out[cat] = n
        return out


async def collect_tenant_media(
    session: AsyncSession, company_id: UUID
) -> MediaManifest:
    """Build the media manifest for a company (read-only)."""
    manifest = MediaManifest(company_id=company_id)

    # Event media: snapshot (+ its thumbnail) and clip.
    events = await session.execute(
        select(Event.snapshot_url, Event.clip_url).where(Event.company_id == company_id)
    )
    for snap_url, clip_url in events.all():
        manifest.add_file("snapshots", snapshot_disk_path(snap_url))
        manifest.add_file("snapshots", thumbnail_disk_path_for_snapshot(snap_url))
        manifest.add_file("clips", clip_disk_path(clip_url))

    # Recordings reuse the clip files; collect any not already caught above.
    recordings = await session.execute(
        select(VideoRecording.file_path).where(VideoRecording.company_id == company_id)
    )
    seen_clips = set(manifest.files.get("clips", []))
    for (file_path,) in recordings.all():
        disk = clip_disk_path(file_path)
        if disk and disk not in seen_clips:
            manifest.add_file("recordings", disk)
            seen_clips.add(disk)

    # Camera preview stills.
    cameras = await session.execute(
        select(Camera.preview_image_url).where(Camera.company_id == company_id)
    )
    for (preview_url,) in cameras.all():
        manifest.add_file(
            "camera_previews",
            _flat_disk_path(preview_url, "camera-previews", "CAMERA_PREVIEW_DIR"),
        )

    # Floor-plan images.
    locations = await session.execute(
        select(Location.map_image_url).where(Location.company_id == company_id)
    )
    for (map_url,) in locations.all():
        manifest.add_file(
            "floor_plans", _flat_disk_path(map_url, "floor-plans", "FLOOR_PLAN_DIR")
        )

    # Company logo.
    logo_url = (
        await session.execute(select(Company.logo_url).where(Company.id == company_id))
    ).scalar_one_or_none()
    manifest.add_file(
        "company_logo", _flat_disk_path(logo_url, "company-logos", "COMPANY_LOGO_DIR")
    )

    # Custom tenant sounds (company_settings.sound_registry.custom_sounds[].url).
    manifest.files.setdefault("tenant_sounds", [])
    for url in await _custom_sound_urls(session, company_id):
        manifest.add_file(
            "tenant_sounds", _flat_disk_path(url, "tenant-sounds", "TENANT_SOUND_DIR")
        )

    # User avatars (stored in users.ui_preferences.avatar_url).
    users = await session.execute(
        select(User.ui_preferences).where(User.company_id == company_id)
    )
    for (prefs,) in users.all():
        avatar_url = (
            (prefs or {}).get("avatar_url") if isinstance(prefs, dict) else None
        )
        manifest.add_file(
            "user_avatars",
            _flat_disk_path(avatar_url, "user-avatars", "USER_AVATAR_DIR"),
        )

    # Per-company subtrees: uploaded stream files (VOD) and export artifacts.
    manifest.add_tree(
        "camera_streams",
        os.path.join(resolve_writable_dir("CAMERA_STREAMS_DIR"), str(company_id)),
    )
    manifest.add_tree(
        "exports", os.path.join(resolve_writable_dir("EXPORTS_DIR"), str(company_id))
    )

    # Drop empty buckets so the report only lists categories with content.
    manifest.files = {k: v for k, v in manifest.files.items() if v}
    return manifest


async def _custom_sound_urls(session: AsyncSession, company_id: UUID) -> list[str]:
    from app.models.setting import CompanySetting

    registry = (
        await session.execute(
            select(CompanySetting.sound_registry).where(
                CompanySetting.company_id == company_id
            )
        )
    ).scalar_one_or_none()
    if not isinstance(registry, dict):
        return []
    sounds = registry.get("custom_sounds") or []
    urls: list[str] = []
    if isinstance(sounds, list):
        for item in sounds:
            if isinstance(item, dict) and isinstance(item.get("url"), str):
                urls.append(item["url"])
    return urls


async def purge_tenant_media(
    session: AsyncSession,
    company_id: UUID,
    *,
    dry_run: bool = True,
    actor=None,
    request=None,
) -> dict:
    """Delete every media file the company owns on disk.

    ``dry_run=True`` (default) only reports. A real run also writes an audit
    record — this is a PDPA-relevant erasure and must be attributable. Returns a
    report dict (counts per category, totals, dry_run flag).
    """
    manifest = await collect_tenant_media(session, company_id)
    counts = manifest.counts()
    total_files = manifest.total_files()
    total_bytes = manifest.total_bytes()

    report = {
        "company_id": str(company_id),
        "dry_run": dry_run,
        "counts": counts,
        "total_files": total_files,
        "total_bytes": total_bytes,
    }

    if dry_run:
        return report

    deleted = 0
    for _category, paths in manifest.files.items():
        for path in paths:
            try:
                os.remove(path)
                deleted += 1
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.error("offboarding: failed to delete %s: %s", path, e)
    for _category, tree in manifest.trees.items():
        # Count the tree's files before removing it so the report reflects every
        # blob deleted, not just the flat ones.
        tree_files = sum(len(names) for _r, _d, names in os.walk(tree))
        try:
            shutil.rmtree(tree)
            deleted += tree_files
        except FileNotFoundError:
            pass
        except OSError as e:
            logger.error("offboarding: failed to remove tree %s: %s", tree, e)

    report["files_deleted"] = deleted

    await audit_service.record(
        session,
        action="tenant.media_purged",
        resource_type="tenant",
        actor=actor,
        company_id=company_id,
        resource_id=str(company_id),
        request=request,
        detail={
            "counts": counts,
            "total_files": total_files,
            "total_bytes": total_bytes,
        },
    )
    logger.info(
        "Tenant %s media purged: %d files, %d bytes (%s)",
        company_id,
        total_files,
        total_bytes,
        counts,
    )
    return report
