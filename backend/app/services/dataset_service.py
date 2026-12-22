import asyncio
import io
import json
import logging
import os
import re
import shutil
import stat
import uuid as uuid_mod
import zipfile
from collections import Counter
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.ai_studio import (
    Dataset,
    DatasetImage,
    DatasetVersion,
    TrainingJob,
    TrainingSweep,
)
from app.models.vision import AIModel
from app.schemas.ai_studio_schema import DatasetCreate, DatasetResponse
from app.utils.runtime_paths import resolve_writable_dir

if TYPE_CHECKING:
    from app.schemas.ai_studio_schema import DatasetDetailResponse

logger = logging.getLogger(__name__)


def _datasets_root() -> str:
    return resolve_writable_dir("DATASETS_DIR")


# AI Studio YOLO ZIP upload (must match frontend/nginx ``client_max_body_size``)
_DATASET_ZIP_MAX_DEFAULT = 3 * 1024 * 1024 * 1024  # 3 GiB
DATASET_ZIP_MAX_BYTES = int(
    os.environ.get("DATASET_ZIP_MAX_BYTES", str(_DATASET_ZIP_MAX_DEFAULT))
)


def dataset_zip_max_bytes_label() -> str:
    """Human-readable cap for API error messages and docs."""
    if DATASET_ZIP_MAX_BYTES >= 1024 * 1024 * 1024:
        gb = DATASET_ZIP_MAX_BYTES / (1024 * 1024 * 1024)
        return f"{gb:g} GB" if abs(gb - round(gb)) < 0.05 else f"{gb:.1f} GB"
    return f"{DATASET_ZIP_MAX_BYTES // (1024 * 1024)} MB"


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def _path_skips_versions(dirpath: str, root: str | None = None) -> bool:
    """Skip ``__MACOSX`` and ``versions/`` children of the walk root.

    Snapshot folders themselves live under ``versions/``, so skip decisions
    are relative to ``root`` rather than the absolute path.
    """
    parts = dirpath.replace("\\", "/").split("/")
    if "__MACOSX" in parts:
        return True
    if root:
        try:
            rel = os.path.relpath(os.path.abspath(dirpath), os.path.abspath(root))
        except ValueError:
            rel = "."
        if rel in (".", os.curdir):
            return False
        return "versions" in rel.replace("\\", "/").split("/")
    return "versions" in parts


async def create_dataset(
    db: AsyncSession, data: DatasetCreate, company_id: UUID
) -> Dataset:
    storage = os.path.join(_datasets_root(), str(company_id), uuid_mod.uuid4().hex[:12])
    os.makedirs(storage, exist_ok=True)
    os.makedirs(os.path.join(storage, "images"), exist_ok=True)
    os.makedirs(os.path.join(storage, "labels"), exist_ok=True)

    dataset = Dataset(
        company_id=company_id,
        name=data.name,
        description=data.description,
        category=data.category,
        storage_path=storage,
        status="ready",
    )
    db.add(dataset)
    await db.flush()
    await db.refresh(dataset)
    return dataset


async def list_datasets(db: AsyncSession, company_id: UUID | None) -> list[Dataset]:
    stmt = select(Dataset)
    if company_id is not None:
        stmt = stmt.where(Dataset.company_id == company_id)
    stmt = stmt.order_by(Dataset.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


_ACTIVE_TRAINING_FOR_DATASET = ("queued", "running")


async def _dataset_list_aggregates(
    db: AsyncSession, dataset_ids: list[UUID]
) -> dict[UUID, dict[str, Any]]:
    if not dataset_ids:
        return {}

    out: dict[UUID, dict[str, Any]] = {did: {} for did in dataset_ids}

    job_rows = (
        await db.execute(
            select(
                TrainingJob.dataset_id,
                func.count().label("total"),
                func.sum(
                    case(
                        (TrainingJob.status.in_(_ACTIVE_TRAINING_FOR_DATASET), 1),
                        else_=0,
                    )
                ).label("active"),
                func.sum(case((TrainingJob.status == "completed", 1), else_=0)).label(
                    "completed"
                ),
            )
            .where(TrainingJob.dataset_id.in_(dataset_ids))
            .group_by(TrainingJob.dataset_id)
        )
    ).all()
    for dataset_id, total, active, completed in job_rows:
        if dataset_id is None:
            continue
        out[dataset_id] = {
            "training_jobs_count": int(total or 0),
            "active_training_jobs_count": int(active or 0),
            "completed_training_jobs_count": int(completed or 0),
        }

    version_rows = (
        (
            await db.execute(
                select(DatasetVersion)
                .where(DatasetVersion.dataset_id.in_(dataset_ids))
                .order_by(DatasetVersion.dataset_id, DatasetVersion.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    seen_version_ds: set[UUID] = set()
    for ver in version_rows:
        bucket = out.setdefault(ver.dataset_id, {})
        bucket["versions_count"] = int(bucket.get("versions_count", 0)) + 1
        if ver.dataset_id not in seen_version_ds:
            bucket["latest_version_label"] = ver.version_label
            seen_version_ds.add(ver.dataset_id)

    return out


def dataset_to_response(
    dataset: Dataset, aggregates: dict[str, Any] | None = None
) -> DatasetResponse:
    """Build API payload with optional list aggregates."""
    agg = aggregates or {}
    return DatasetResponse(
        id=dataset.id,
        company_id=dataset.company_id,
        name=dataset.name,
        description=dataset.description,
        category=dataset.category,
        image_count=dataset.image_count,
        storage_path=dataset.storage_path,
        status=dataset.status,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
        training_jobs_count=int(agg.get("training_jobs_count", 0)),
        active_training_jobs_count=int(agg.get("active_training_jobs_count", 0)),
        completed_training_jobs_count=int(agg.get("completed_training_jobs_count", 0)),
        versions_count=int(agg.get("versions_count", 0)),
        latest_version_label=agg.get("latest_version_label"),
    )


async def list_datasets_for_api(
    db: AsyncSession, company_id: UUID | None
) -> list[DatasetResponse]:
    rows = await list_datasets(db, company_id)
    if not rows:
        return []
    agg_map = await _dataset_list_aggregates(db, [r.id for r in rows])
    return [dataset_to_response(r, agg_map.get(r.id)) for r in rows]


async def get_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> Dataset:
    stmt = (
        select(Dataset)
        .options(selectinload(Dataset.images))
        .where(Dataset.id == dataset_id)
    )
    if company_id is not None:
        stmt = stmt.where(Dataset.company_id == company_id)
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise NotFoundException(detail="Dataset not found")
    return dataset


async def get_dataset_for_api(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> "DatasetDetailResponse":
    """Detail payload with images + list aggregates (training counts, versions)."""
    from app.schemas.ai_studio_schema import DatasetDetailResponse, DatasetImageResponse

    dataset = await get_dataset(db, dataset_id, company_id)
    agg_map = await _dataset_list_aggregates(db, [dataset.id])
    base = dataset_to_response(dataset, agg_map.get(dataset.id))
    images = [DatasetImageResponse.model_validate(img) for img in dataset.images]
    return DatasetDetailResponse(**base.model_dump(), images=images)


_ACTIVE_TRAINING_STATUSES = ("queued", "running")
_ACTIVE_SWEEP_STATUSES = ("queued", "running")


async def delete_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> None:
    """Remove dataset files and DB row; training history keeps name snapshots."""
    dataset = await get_dataset(db, dataset_id, company_id)

    active_jobs = await db.execute(
        select(func.count())
        .select_from(TrainingJob)
        .where(
            TrainingJob.dataset_id == dataset_id,
            TrainingJob.status.in_(_ACTIVE_TRAINING_STATUSES),
        )
    )
    if (active_jobs.scalar() or 0) > 0:
        raise BadRequestException(
            detail=(
                "Cannot delete this dataset while a training job is queued or running. "
                "Cancel the job first, then delete the dataset."
            )
        )

    active_sweeps = await db.execute(
        select(func.count())
        .select_from(TrainingSweep)
        .where(
            TrainingSweep.dataset_id == dataset_id,
            TrainingSweep.status.in_(_ACTIVE_SWEEP_STATUSES),
        )
    )
    if (active_sweeps.scalar() or 0) > 0:
        raise BadRequestException(
            detail=(
                "Cannot delete this dataset while a hyperparameter sweep is active. "
                "Wait for it to finish or cancel related jobs first."
            )
        )

    storage_path = dataset.storage_path
    await db.delete(dataset)
    await db.flush()

    if storage_path and os.path.isdir(storage_path):
        try:
            shutil.rmtree(storage_path, ignore_errors=True)
        except OSError:
            logger.warning(
                "Could not remove dataset storage at %s", storage_path, exc_info=True
            )


async def add_images_to_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None, files: list
) -> list[DatasetImage]:
    dataset = await get_dataset(db, dataset_id, company_id)
    images_dir = os.path.join(dataset.storage_path or _datasets_root(), "images")
    os.makedirs(images_dir, exist_ok=True)

    saved: list[DatasetImage] = []
    for file in files:
        ext = os.path.splitext(file.filename or "img.jpg")[1] or ".jpg"
        filename = f"{uuid_mod.uuid4().hex[:12]}{ext}"
        filepath = os.path.join(images_dir, filename)

        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)

        img = DatasetImage(
            dataset_id=dataset.id,
            file_path=filepath,
            label=os.path.splitext(file.filename or "")[0],
        )
        db.add(img)
        saved.append(img)

    dataset.image_count = (dataset.image_count or 0) + len(saved)
    await db.flush()
    for img in saved:
        await db.refresh(img)
    return saved


def _clear_dataset_storage_contents(root: str) -> None:
    if not os.path.isdir(root):
        return
    for name in os.listdir(root):
        path = os.path.join(root, name)
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                os.unlink(path)
            except OSError:
                pass


def _destination_under_root(root: str, relative_path: str) -> str | None:
    dest = os.path.normpath(os.path.join(root, relative_path))
    root_norm = os.path.normpath(os.path.abspath(root))
    dest_abs = os.path.normpath(os.path.abspath(dest))
    if dest_abs != root_norm and not dest_abs.startswith(root_norm + os.sep):
        return None
    return dest_abs


def _single_wrapper_prefix(names: list[str]) -> str:
    """Strip one top-level folder if all entries live under it (Roboflow export)."""
    normalized: list[str] = []
    for n in names:
        n = n.replace("\\", "/").strip()
        if not n or n.startswith("__MACOSX"):
            continue
        normalized.append(n)
    if not normalized:
        return ""
    first_segments = {p.split("/")[0] for p in normalized}
    if len(first_segments) != 1:
        return ""
    root_dir = next(iter(first_segments))
    if root_dir in (".", "..") or root_dir.startswith(".."):
        return ""
    skip_roots = {"train", "valid", "val", "test", "images", "labels"}
    if root_dir in skip_roots:
        return ""
    if not all(p == root_dir or p.startswith(root_dir + "/") for p in normalized):
        return ""
    return root_dir + "/"


def _count_images_under(root: str) -> int:
    n = 0
    for dirpath, _, filenames in os.walk(root):
        if _path_skips_versions(dirpath, root):
            continue
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in IMAGE_EXTS:
                n += 1
    return n


def _normalize_roboflow_yaml_under(root: str) -> None:
    pattern_repls = [
        (re.compile(r"^train:\s*\.\./train/", re.MULTILINE), "train: train/"),
        (re.compile(r"^val:\s*\.\./valid/", re.MULTILINE), "val: valid/"),
        (re.compile(r"^val:\s*\.\./val/", re.MULTILINE), "val: valid/"),
        (re.compile(r"^test:\s*\.\./test/", re.MULTILINE), "test: test/"),
        (re.compile(r"^path:\s*.*$\n?", re.MULTILINE), ""),
    ]
    for dirpath, _, filenames in os.walk(root):
        if _path_skips_versions(dirpath, root):
            continue
        if "data.yaml" not in filenames:
            continue
        path = os.path.join(dirpath, "data.yaml")
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        new = text
        for rx, repl in pattern_repls:
            new = rx.sub(repl, new)
        if new != text:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)


def extract_yolo_zip_bytes(storage_root: str, raw: bytes) -> int:
    """
    Extract a YOLO-format ZIP under storage_root (replaces existing files in that folder).
    Returns number of files written. Raises BadRequestException on invalid or unsafe archives.
    """
    if not raw:
        raise BadRequestException(detail="Empty file")
    if len(raw) > DATASET_ZIP_MAX_BYTES:
        raise BadRequestException(
            detail=f"ZIP file too large (maximum {dataset_zip_max_bytes_label()})",
        )
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise BadRequestException(detail="Not a valid ZIP archive")

    os.makedirs(storage_root, exist_ok=True)
    root_abs = os.path.abspath(storage_root)
    _clear_dataset_storage_contents(root_abs)

    buf = io.BytesIO(raw)
    extracted = 0
    with zipfile.ZipFile(buf, "r") as zf:
        prefix = _single_wrapper_prefix(zf.namelist())
        for member in zf.infolist():
            if member.is_dir():
                continue
            ext_attr = member.external_attr >> 16
            if ext_attr and stat.S_ISLNK(ext_attr):
                raise BadRequestException(detail="ZIP must not contain symbolic links")

            name = member.filename.replace("\\", "/")
            if "__MACOSX" in name.split("/"):
                continue

            rel = name[len(prefix) :] if prefix and name.startswith(prefix) else name
            rel = rel.lstrip("/")
            if not rel:
                continue

            dest = _destination_under_root(root_abs, rel)
            if dest is None:
                raise BadRequestException(detail="ZIP contains unsafe paths")

            parent = os.path.dirname(dest)
            if parent:
                os.makedirs(parent, exist_ok=True)

            with zf.open(member, "r") as src:
                data = src.read()
            with open(dest, "wb") as out:
                out.write(data)
            try:
                os.chmod(dest, stat.S_IMODE(os.stat(dest).st_mode) & 0o666)
            except OSError:
                pass
            extracted += 1

    _normalize_roboflow_yaml_under(root_abs)
    return extracted


async def add_yolo_zip_to_dataset(
    db: AsyncSession,
    dataset_id: UUID,
    company_id: UUID | None,
    file_bytes: bytes,
    *,
    snapshot: bool = True,
    created_by: UUID | None = None,
) -> tuple[int, int]:
    """Replace dataset storage with ZIP contents; clear DatasetImage rows.

    When ``snapshot=True`` (default) the extracted contents are written into
    a fresh immutable subfolder ``<storage>/versions/v_<ts>/`` and a
    ``DatasetVersion`` row is recorded. ``dataset.storage_path`` keeps its
    legacy root so existing consumers continue to find files via the same
    layout — we copy/link the newest version into the root tree on first
    snapshot for backwards compatibility.

    Returns ``(files_written, image_count)``.
    """
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path
    if not root:
        raise BadRequestException(detail="Dataset has no storage path")

    loop = asyncio.get_running_loop()

    if snapshot:
        # Phase 3.6 — write into immutable ``versions/v_<ts>/`` subfolder.
        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        version_label = f"v_{ts}"
        version_root = os.path.abspath(os.path.join(root, "versions", version_label))
        os.makedirs(version_root, exist_ok=True)
    else:
        version_root = os.path.abspath(root)
        version_label = ""

    try:
        n_files = await loop.run_in_executor(
            None, partial(extract_yolo_zip_bytes, version_root, file_bytes)
        )
    except BadRequestException:
        raise
    except zipfile.BadZipFile:
        raise BadRequestException(detail="Corrupt ZIP archive") from None

    image_count = _count_images_under(version_root)

    if snapshot:
        # Mirror latest version contents into the legacy root so training jobs
        # that don't know about versions still see the newest data.
        _refresh_root_from_version(os.path.abspath(root), version_root)
        prior = await list_dataset_versions(db, dataset.id, company_id)
        version_row = DatasetVersion(
            dataset_id=dataset.id,
            version_label=version_label,
            storage_path=version_root,
            image_count=image_count,
            manifest={"source": "yolo_zip", "files": n_files},
            parent_version_id=prior[0].id if prior else None,
            created_by=created_by,
        )
        db.add(version_row)

    await reindex_dataset_images_from_disk(db, dataset)
    dataset.image_count = image_count
    dataset.status = "ready"
    await db.flush()
    await db.refresh(dataset)
    return n_files, dataset.image_count


def _version_storage_is_confined(root_abs: str, version_root: str) -> bool:
    """True when ``version_root`` is a directory under ``root_abs/versions``."""
    versions_abs = os.path.abspath(os.path.join(root_abs, "versions"))
    resolved = os.path.abspath(version_root)
    try:
        common = os.path.commonpath([versions_abs, resolved])
    except ValueError:
        return False
    return common == versions_abs and os.path.isdir(resolved)


def _refresh_root_from_version(
    root_abs: str, version_root: str, *, strict: bool = False
) -> None:
    """Replace ``root_abs`` (excluding ``versions/``) with contents from ``version_root``."""
    if not os.path.isdir(root_abs):
        if strict:
            raise BadRequestException(detail="Dataset storage is missing")
        return
    try:
        for entry in os.listdir(root_abs):
            if entry == "versions":
                continue
            target = os.path.join(root_abs, entry)
            if os.path.isdir(target):
                shutil.rmtree(target)
            else:
                os.unlink(target)
        for entry in os.listdir(version_root):
            if entry == "versions":
                continue
            src = os.path.join(version_root, entry)
            dst = os.path.join(root_abs, entry)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
    except OSError as exc:
        logger.exception("Failed to refresh dataset root from version %s", version_root)
        if strict:
            raise BadRequestException(
                detail="Failed to restore dataset version"
            ) from exc


async def list_dataset_versions(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> list[DatasetVersion]:
    """Return immutable dataset snapshots ordered newest-first."""
    dataset = await get_dataset(db, dataset_id, company_id)
    stmt = (
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.created_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _normalize_class_names(names: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in names:
        name = str(raw or "").strip()
        if not name:
            continue
        key = name.lower()
        if key in seen:
            raise BadRequestException(detail=f"Duplicate class name: {name}")
        seen.add(key)
        out.append(name)
    if not out:
        raise BadRequestException(detail="At least one class name is required")
    if len(out) > 200:
        raise BadRequestException(detail="Too many class names")
    return out


def write_dataset_class_names(root: str, names: list[str]) -> list[str]:
    """Write ``nc`` and ``names`` into the working-copy ``data.yaml``."""
    cleaned = _normalize_class_names(names)
    root_abs = os.path.abspath(root)
    os.makedirs(root_abs, exist_ok=True)
    yaml_path = os.path.join(root_abs, "data.yaml")
    text = ""
    if os.path.isfile(yaml_path):
        with open(yaml_path, encoding="utf-8") as fh:
            text = fh.read()
    names_line = "names: [" + ", ".join(json.dumps(n) for n in cleaned) + "]"
    if re.search(r"^nc:\s*", text, re.MULTILINE):
        text = re.sub(
            r"^nc:\s*.*$", f"nc: {len(cleaned)}", text, count=1, flags=re.MULTILINE
        )
    else:
        text = text.rstrip() + f"\nnc: {len(cleaned)}\n"
    if re.search(r"^names:\s*\[", text, re.MULTILINE):
        text = re.sub(
            r"^names:\s*\[.*?\]",
            names_line,
            text,
            count=1,
            flags=re.MULTILINE | re.DOTALL,
        )
    elif re.search(r"^names:\s*$", text, re.MULTILINE):
        text = re.sub(
            r"^names:\s*\n(?:[ \t]+- .+\n?)+",
            names_line + "\n",
            text,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        text = text.rstrip() + f"\n{names_line}\n"
    with open(yaml_path, "w", encoding="utf-8") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")
    return cleaned


def _working_data_yaml(root: str) -> str | None:
    root_abs = os.path.abspath(root)
    direct = os.path.join(root_abs, "data.yaml")
    if os.path.isfile(direct):
        return direct
    for dirpath, _, filenames in os.walk(root_abs):
        if _path_skips_versions(dirpath, root_abs):
            continue
        if "data.yaml" in filenames:
            return os.path.join(dirpath, "data.yaml")
    return None


def _root_images_populated(root: str) -> bool:
    img_dir = os.path.join(root, "images")
    if not os.path.isdir(img_dir):
        return False
    for fn in os.listdir(img_dir):
        if os.path.splitext(fn)[1].lower() in IMAGE_EXTS:
            return True
    return False


def _iter_working_images(root: str) -> list[str]:
    found: list[str] = []
    root_abs = os.path.abspath(root)
    if not os.path.isdir(root_abs):
        return found
    skip_splits = _root_images_populated(root_abs)
    split_dirs = {"train", "valid", "val", "test"}
    for dirpath, dirnames, filenames in os.walk(root_abs):
        if _path_skips_versions(dirpath, root_abs):
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in ("versions", "__MACOSX")]
        if skip_splits:
            rel = os.path.relpath(dirpath, root_abs).replace("\\", "/")
            top = rel.split("/", 1)[0] if rel not in (".", "") else ""
            if top in split_dirs:
                dirnames[:] = []
                continue
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in IMAGE_EXTS:
                found.append(os.path.join(dirpath, fn))
    found.sort()
    return found


def _label_path_for_image(image_path: str) -> str:
    direct = os.path.splitext(image_path)[0] + ".txt"
    if os.path.isfile(direct):
        return direct
    parent = os.path.dirname(image_path)
    stem = os.path.splitext(os.path.basename(image_path))[0]
    # YOLO layout keeps labels beside a sibling ``labels`` folder.
    if os.path.basename(parent) == "images":
        sibling = os.path.join(os.path.dirname(parent), "labels", stem + ".txt")
        if os.path.isfile(sibling):
            return sibling
    return direct


def _annotations_from_yolo_txt(
    image_path: str, names: list[str]
) -> dict[str, Any] | None:
    txt_path = _label_path_for_image(image_path)
    if not os.path.isfile(txt_path):
        return None
    bboxes: list[dict[str, Any]] = []
    try:
        with open(txt_path, encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) < 5:
                    continue
                try:
                    cid = int(parts[0])
                    cx, cy, w, h = (float(v) for v in parts[1:5])
                except ValueError:
                    continue
                x = max(0.0, min(1.0, cx - w / 2.0))
                y = max(0.0, min(1.0, cy - h / 2.0))
                cname = names[cid] if 0 <= cid < len(names) else f"class_{cid}"
                bboxes.append(
                    {
                        "class_id": cid,
                        "class_name": cname,
                        "bbox": [x, y, max(0.0, min(1.0, w)), max(0.0, min(1.0, h))],
                    }
                )
    except OSError:
        return None
    if not bboxes:
        return None
    return {
        "manual": False,
        "labels": [
            {"class_id": b["class_id"], "class_name": b["class_name"]} for b in bboxes
        ],
        "bboxes": bboxes,
    }


async def reindex_dataset_images_from_disk(db: AsyncSession, dataset: Dataset) -> int:
    """Replace ``dataset_images`` rows from the working copy on disk."""
    root = dataset.storage_path
    if not root or not os.path.isdir(root):
        await db.execute(
            delete(DatasetImage).where(DatasetImage.dataset_id == dataset.id)
        )
        return 0
    names = _read_class_names(root)
    images = _iter_working_images(root)
    await db.execute(delete(DatasetImage).where(DatasetImage.dataset_id == dataset.id))
    for path in images:
        db.add(
            DatasetImage(
                dataset_id=dataset.id,
                file_path=path,
                label=os.path.splitext(os.path.basename(path))[0],
                annotations=_annotations_from_yolo_txt(path, names),
            )
        )
    dataset.image_count = len(images)
    await db.flush()
    return len(images)


def ensure_yolo_layout(root: str, names: list[str] | None = None) -> str:
    """Create a minimal YOLO tree when the working copy has images but no data.yaml."""
    root_abs = os.path.abspath(root)
    existing = _working_data_yaml(root_abs)
    class_names = names or _read_class_names(root_abs) or ["object"]
    if existing:
        if names:
            write_dataset_class_names(os.path.dirname(existing), class_names)
        return existing

    images = _iter_working_images(root_abs)
    if not images:
        raise BadRequestException(
            detail="Dataset has no images. Upload images or a YOLO ZIP before training."
        )

    train_img = os.path.join(root_abs, "train", "images")
    train_lbl = os.path.join(root_abs, "train", "labels")
    val_img = os.path.join(root_abs, "valid", "images")
    val_lbl = os.path.join(root_abs, "valid", "labels")
    for folder in (train_img, train_lbl, val_img, val_lbl):
        os.makedirs(folder, exist_ok=True)

    split_at = max(1, int(len(images) * 0.8)) if len(images) > 1 else len(images)
    train_set = images[:split_at]
    val_set = images[split_at:] or images[:1]

    def _place(src: str, dest_img_dir: str, dest_lbl_dir: str) -> None:
        dest_img = os.path.join(dest_img_dir, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dest_img):
            shutil.copy2(src, dest_img)
        src_txt = _label_path_for_image(src)
        dest_txt = os.path.join(
            dest_lbl_dir, os.path.splitext(os.path.basename(src))[0] + ".txt"
        )
        if os.path.isfile(src_txt):
            shutil.copy2(src_txt, dest_txt)
        elif not os.path.isfile(dest_txt):
            with open(dest_txt, "w", encoding="utf-8") as fh:
                fh.write("")

    for src in train_set:
        _place(src, train_img, train_lbl)
    for src in val_set:
        _place(src, val_img, val_lbl)

    yaml_path = os.path.join(root_abs, "data.yaml")
    with open(yaml_path, "w", encoding="utf-8") as fh:
        fh.write(
            "train: train/images\n"
            "val: valid/images\n"
            f"nc: {len(class_names)}\n"
            "names: [" + ", ".join(json.dumps(n) for n in class_names) + "]\n"
        )
    return yaml_path


async def get_dataset_classes(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> list[str]:
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path or ""
    names = _read_class_names(root) if root else []
    return names


async def update_dataset_classes(
    db: AsyncSession,
    dataset_id: UUID,
    company_id: UUID | None,
    names: list[str],
) -> list[str]:
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path
    if not root:
        raise BadRequestException(detail="Dataset has no storage path")
    cleaned = write_dataset_class_names(root, names)
    await db.flush()
    return cleaned


def _copy_working_tree(src_root: str, dest_root: str) -> int:
    """Copy the working dataset tree, excluding immutable ``versions/`` folders."""
    src_abs = os.path.abspath(src_root)
    dest_abs = os.path.abspath(dest_root)
    os.makedirs(dest_abs, exist_ok=True)
    copied = 0
    for dirpath, dirnames, filenames in os.walk(src_abs):
        dirnames[:] = [d for d in dirnames if d != "versions" and d != "__MACOSX"]
        rel = os.path.relpath(dirpath, src_abs)
        target_dir = dest_abs if rel == "." else os.path.join(dest_abs, rel)
        os.makedirs(target_dir, exist_ok=True)
        for fn in filenames:
            shutil.copy2(os.path.join(dirpath, fn), os.path.join(target_dir, fn))
            copied += 1
    return copied


async def snapshot_dataset_version(
    db: AsyncSession,
    dataset_id: UUID,
    company_id: UUID | None,
    *,
    created_by: UUID | None = None,
    source: str = "manual",
    require_layout: bool = True,
) -> DatasetVersion:
    """Freeze the working copy into ``versions/v_<ts>/``."""
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path
    if not root or not os.path.isdir(root):
        raise BadRequestException(detail="Dataset has no storage path")
    if require_layout:
        ensure_yolo_layout(root)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    version_label = f"v_{ts}"
    version_root = os.path.abspath(os.path.join(root, "versions", version_label))
    if os.path.exists(version_root):
        version_label = f"v_{ts}_{uuid_mod.uuid4().hex[:6]}"
        version_root = os.path.abspath(os.path.join(root, "versions", version_label))
    copied = _copy_working_tree(root, version_root)
    prior = await list_dataset_versions(db, dataset.id, company_id)
    row = DatasetVersion(
        dataset_id=dataset.id,
        version_label=version_label,
        storage_path=version_root,
        image_count=_count_images_under(version_root),
        manifest={"source": source, "files": copied},
        parent_version_id=prior[0].id if prior else None,
        created_by=created_by,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    return row


async def restore_dataset_version(
    db: AsyncSession,
    dataset_id: UUID,
    version_id: UUID,
    company_id: UUID | None,
    *,
    created_by: UUID | None = None,
) -> DatasetVersion:
    """Snapshot the working copy, then replace it with an immutable version."""
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path
    if not root or not os.path.isdir(root):
        raise BadRequestException(detail="Dataset has no storage path")
    stmt = select(DatasetVersion).where(
        DatasetVersion.id == version_id,
        DatasetVersion.dataset_id == dataset.id,
    )
    version = (await db.execute(stmt)).scalar_one_or_none()
    if version is None:
        raise NotFoundException(detail="Dataset version not found")
    root_abs = os.path.abspath(root)
    version_root = os.path.abspath(version.storage_path or "")
    if not _version_storage_is_confined(root_abs, version_root):
        raise BadRequestException(detail="Dataset version storage is missing")

    await snapshot_dataset_version(
        db,
        dataset.id,
        company_id,
        created_by=created_by,
        source="pre_restore",
        require_layout=False,
    )
    _refresh_root_from_version(root_abs, version_root, strict=True)
    await reindex_dataset_images_from_disk(db, dataset)
    dataset.status = "ready"
    await db.flush()
    await db.refresh(version)
    return version


async def resolve_training_dataset_version(
    db: AsyncSession,
    dataset: Dataset,
    company_id: UUID | None,
    dataset_version_id: UUID | None,
    *,
    created_by: UUID | None = None,
) -> DatasetVersion:
    """Pick the requested snapshot, else the latest, else create one."""
    if dataset.storage_path:
        ensure_yolo_layout(dataset.storage_path)
    if dataset_version_id is not None:
        stmt = select(DatasetVersion).where(
            DatasetVersion.id == dataset_version_id,
            DatasetVersion.dataset_id == dataset.id,
        )
        row = (await db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise NotFoundException(detail="Dataset version not found")
        if not row.storage_path or not os.path.isdir(row.storage_path):
            raise BadRequestException(detail="Dataset version storage is missing")
        return row
    versions = await list_dataset_versions(db, dataset.id, company_id)
    if versions:
        return versions[0]
    return await snapshot_dataset_version(
        db,
        dataset.id,
        company_id,
        created_by=created_by,
        source="train",
    )


# ── Phase 2.1: Annotation editor ───────────────────────────────────────────


def _write_yolo_label_file(image_path: str, annotations: list[dict[str, Any]]) -> None:
    """Write YOLO ``.txt`` mirror next to the image (best-effort)."""
    if not image_path:
        return
    txt_path = os.path.splitext(image_path)[0] + ".txt"
    lines: list[str] = []
    for ann in annotations:
        try:
            cid = int(ann.get("class_id"))
        except (TypeError, ValueError):
            continue
        bbox = ann.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        # bbox here is normalized (x, y, w, h) — already in YOLO format
        x, y, w, h = [float(v) for v in bbox]
        # Convert (x, y, w, h) to (cx, cy, w, h) if x/y look like top-left
        # Convention: API expects [x, y, w, h] with x/y as top-left normalized.
        cx = max(0.0, min(1.0, x + w / 2.0))
        cy = max(0.0, min(1.0, y + h / 2.0))
        cw = max(0.0, min(1.0, w))
        ch = max(0.0, min(1.0, h))
        lines.append(f"{cid} {cx:.6f} {cy:.6f} {cw:.6f} {ch:.6f}")

    try:
        os.makedirs(os.path.dirname(txt_path) or ".", exist_ok=True)
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except OSError:
        logger.exception("Failed to write YOLO label file %s", txt_path)


async def get_dataset_image_file(
    db: AsyncSession, image_id: UUID, company_id: UUID | None
) -> str:
    """Return an on-disk image path that belongs to the caller's dataset."""
    stmt = (
        select(DatasetImage)
        .options(selectinload(DatasetImage.dataset))
        .where(DatasetImage.id == image_id)
    )
    img = (await db.execute(stmt)).scalar_one_or_none()
    if img is None or img.dataset is None:
        raise NotFoundException(detail="dataset_image_not_found")
    if company_id is not None and img.dataset.company_id != company_id:
        raise NotFoundException(detail="dataset_image_not_found")
    root = os.path.abspath(img.dataset.storage_path or "")
    path = os.path.abspath(img.file_path or "")
    if not root or not path.startswith(root + os.sep) or not os.path.isfile(path):
        raise NotFoundException(detail="dataset_image_file_missing")
    return path


async def update_image_annotations(
    db: AsyncSession,
    *,
    image_id: UUID,
    company_id: UUID | None,
    annotations: list[dict[str, Any]],
    width: int | None = None,
    height: int | None = None,
) -> DatasetImage:
    stmt = (
        select(DatasetImage)
        .options(selectinload(DatasetImage.dataset))
        .where(DatasetImage.id == image_id)
    )
    img = (await db.execute(stmt)).scalar_one_or_none()
    if img is None:
        raise NotFoundException(detail="dataset_image_not_found")
    if (
        company_id is not None
        and img.dataset is not None
        and img.dataset.company_id != company_id
    ):
        raise NotFoundException(detail="dataset_image_not_found")

    img.annotations = {
        "manual": True,
        "labels": [
            {"class_id": a.get("class_id"), "class_name": a.get("class_name")}
            for a in annotations
        ],
        "bboxes": annotations,
    }
    if width is not None:
        img.width = int(width)
    if height is not None:
        img.height = int(height)

    # Mirror to YOLO .txt
    _write_yolo_label_file(img.file_path, annotations)

    await db.commit()
    await db.refresh(img)
    return img


# ── Phase 2.7: Dataset health stats ────────────────────────────────────────


def _count_split_under(root: str, split_name: str) -> int:
    """Count images under <root>/<split_name>/ (Roboflow / YOLO layout)."""
    base = os.path.join(root, split_name)
    if not os.path.isdir(base):
        return 0
    n = 0
    for dirpath, _, filenames in os.walk(base):
        if "__MACOSX" in dirpath.replace("\\", "/"):
            continue
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in IMAGE_EXTS:
                n += 1
    return n


def _class_distribution_under(root: str) -> Counter:
    """Walk YOLO label .txt files, return Counter{class_id: count}."""
    out: Counter = Counter()
    for dirpath, _, filenames in os.walk(root):
        if _path_skips_versions(dirpath, root):
            continue
        for fn in filenames:
            if not fn.endswith(".txt") or fn in ("data.yaml", "README.txt"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                with open(path, encoding="utf-8") as fh:
                    for line in fh:
                        parts = line.strip().split()
                        if len(parts) < 5:
                            continue
                        try:
                            cid = int(parts[0])
                        except ValueError:
                            continue
                        out[cid] += 1
            except OSError:
                continue
    return out


def read_dataset_class_names(root: str) -> list[str]:
    return _read_class_names(root)


def _read_class_names(root: str) -> list[str]:
    """Look at data.yaml ``names`` for human-readable class labels."""
    for dirpath, _, filenames in os.walk(root):
        if _path_skips_versions(dirpath, root):
            continue
        if "data.yaml" in filenames:
            try:
                with open(os.path.join(dirpath, "data.yaml"), encoding="utf-8") as f:
                    text = f.read()
            except OSError:
                continue
            # Parse `names: [...]` or `names:` block
            m = re.search(r"^names:\s*\[(.+?)\]", text, re.MULTILINE | re.DOTALL)
            if m:
                items = [s.strip().strip("'").strip('"') for s in m.group(1).split(",")]
                return [s for s in items if s]
            m2 = re.search(r"^names:\s*\n((?:\s+-\s+.+\n?)+)", text, re.MULTILINE)
            if m2:
                lines = m2.group(1).splitlines()
                return [
                    ln.split("-", 1)[1].strip().strip("'").strip('"')
                    for ln in lines
                    if "-" in ln
                ]
    return []


async def get_dataset_stats(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> dict[str, Any]:
    dataset = await get_dataset(db, dataset_id, company_id)

    # Total + labeled count from DB
    total_db = (
        await db.scalar(
            select(func.count(DatasetImage.id)).where(
                DatasetImage.dataset_id == dataset_id
            )
        )
        or 0
    )
    labeled_db = (
        await db.scalar(
            select(func.count(DatasetImage.id)).where(
                DatasetImage.dataset_id == dataset_id,
                DatasetImage.annotations.isnot(None),
            )
        )
        or 0
    )

    root = os.path.abspath(dataset.storage_path) if dataset.storage_path else ""
    train_n = val_n = test_n = 0
    class_dist: list[dict[str, Any]] = []
    warnings: list[str] = []

    if root and os.path.isdir(root):
        train_n = _count_split_under(root, "train")
        val_n = _count_split_under(root, "valid") or _count_split_under(root, "val")
        test_n = _count_split_under(root, "test")
        names = _read_class_names(root)
        dist = _class_distribution_under(root)
        for cid, cnt in sorted(dist.items()):
            name = names[cid] if 0 <= cid < len(names) else f"class_{cid}"
            class_dist.append({"class_name": name, "count": int(cnt)})

        # Warnings
        for entry in class_dist:
            if entry["count"] < 50:
                warnings.append(
                    f"Class '{entry['class_name']}' has only {entry['count']} samples (< 50 recommended)"
                )
        # File-system disk total
        fs_total = _count_images_under(root)
        if fs_total != int(total_db):
            warnings.append(
                f"DB image_count ({total_db}) does not match files on disk ({fs_total})"
            )

    if val_n == 0 and train_n > 0:
        warnings.append(
            "No validation split — training cannot compute mAP without 'valid' set"
        )

    return {
        "total_images": int(total_db) or _count_images_under(root)
        if root
        else int(total_db),
        "labeled_images": int(labeled_db),
        "unlabeled_images": max(0, int(total_db) - int(labeled_db)),
        "class_distribution": class_dist,
        "train_count": train_n,
        "val_count": val_n,
        "test_count": test_n,
        "warnings": warnings,
    }


# ── Phase 3.8: Auto-label queue ────────────────────────────────────────────


AUTO_LABEL_QUEUE_KEY = "ai_vision:auto_label_queue"


# ── Phase 2.6: Save-to-dataset shortcuts ─────────────────────────────────


async def copy_external_image_into_dataset(
    db: AsyncSession,
    *,
    dataset_id: UUID,
    company_id: UUID | None,
    source_path: str,
    label: str | None = None,
    suggested_annotations: list[dict[str, Any]] | None = None,
) -> DatasetImage:
    """Copy an existing file on disk into the dataset's ``images/`` folder.

    ``source_path`` is resolved relative to known mount roots
    (``snapshots``, ``clips``, ``playground``) when given as URL-style
    ``/snapshots/...``; absolute filesystem paths are accepted as-is.
    """
    dataset = await get_dataset(db, dataset_id, company_id)

    if source_path.startswith(("/snapshots/", "/clips/", "/playground/")):
        # Map URL → on-disk path. ``/snapshots/foo.jpg`` lives at ``/app/snapshots/foo.jpg``.
        rel = source_path.lstrip("/")
        candidates = [os.path.join("/app", rel)]
    else:
        candidates = [source_path]

    src_resolved = next((p for p in candidates if p and os.path.isfile(p)), None)
    if src_resolved is None:
        raise BadRequestException(detail=f"source_path_not_found:{source_path}")

    images_dir = os.path.join(dataset.storage_path or _datasets_root(), "images")
    os.makedirs(images_dir, exist_ok=True)
    ext = os.path.splitext(src_resolved)[1].lower() or ".jpg"
    if ext not in IMAGE_EXTS:
        ext = ".jpg"
    filename = f"{uuid_mod.uuid4().hex[:12]}{ext}"
    dest = os.path.join(images_dir, filename)

    try:
        shutil.copy2(src_resolved, dest)
    except OSError as exc:
        raise BadRequestException(detail=f"copy_failed:{exc}") from exc

    annotations: dict[str, Any] | None = None
    if suggested_annotations:
        # Mirror to YOLO .txt as well
        _write_yolo_label_file(dest, suggested_annotations)
        annotations = {
            "auto": True,
            "source": "save_to_dataset",
            "bboxes": suggested_annotations,
        }

    img = DatasetImage(
        dataset_id=dataset.id,
        file_path=dest,
        label=label,
        annotations=annotations,
    )
    db.add(img)
    dataset.image_count = (dataset.image_count or 0) + 1
    await db.commit()
    await db.refresh(img)
    return img


async def import_dataset_format(
    db: AsyncSession,
    *,
    dataset_id: UUID,
    company_id: UUID | None,
    format_name: str,
    file_bytes: bytes,
) -> dict[str, Any]:
    """Phase 3.8 — convert ``file_bytes`` (COCO / VOC / labelme / CVAT) to YOLO
    annotations and write them into the dataset.

    Images themselves are NOT extracted from the archive — callers usually
    upload the images via the regular ``/dataset-images`` endpoint or YOLO ZIP
    first, then attach annotations afterwards. We match annotation rows to
    existing ``DatasetImage`` rows by *basename* so naming conventions across
    formats line up.
    """
    from app.services.dataset_format_converters import convert_to_yolo

    if format_name.lower().strip() not in {"coco", "voc", "labelme", "cvat"}:
        raise BadRequestException(detail="unsupported_import_format")

    dataset = await get_dataset(db, dataset_id, company_id)
    try:
        result = convert_to_yolo(format_name, file_bytes)
    except (ValueError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        raise BadRequestException(detail=f"convert_failed:{exc}") from exc

    by_basename: dict[str, DatasetImage] = {}
    images = await db.execute(
        select(DatasetImage).where(DatasetImage.dataset_id == dataset.id)
    )
    for img in images.scalars().all():
        base = os.path.basename(img.file_path or "").lower()
        if base:
            by_basename[base] = img

    matched = 0
    for entry in result.images:
        base = os.path.basename(entry.image_relpath or "").lower()
        if not base:
            continue
        img = by_basename.get(base)
        if img is None:
            continue
        img.annotations = {
            "manual": False,
            "source": f"import_{format_name.lower()}",
            "bboxes": entry.annotations,
        }
        if entry.width:
            img.width = entry.width
        if entry.height:
            img.height = entry.height
        if img.file_path and entry.annotations:
            _write_yolo_label_file(img.file_path, entry.annotations)
        matched += 1

    await db.commit()
    return {
        "format": format_name,
        "matched_images": matched,
        "unmatched_images": len(result.images) - matched,
        "classes": result.classes,
    }


async def export_dataset_format(
    db: AsyncSession,
    *,
    dataset_id: UUID,
    company_id: UUID | None,
    format_name: str,
) -> tuple[bytes, str, str]:
    """Phase 3.8 — export YOLO annotations for ``dataset_id`` into the
    requested format. Returns ``(bytes, mime, filename)``.
    """
    from app.services.dataset_format_converters import (
        ConvertedAnnotation,
        convert_from_yolo,
    )

    if format_name.lower().strip() not in {"coco", "voc"}:
        raise BadRequestException(detail="unsupported_export_format")

    dataset = await get_dataset(db, dataset_id, company_id)
    rows = await db.execute(
        select(DatasetImage).where(DatasetImage.dataset_id == dataset.id)
    )
    images: list[ConvertedAnnotation] = []
    classes: list[str] = []
    cls_idx: dict[str, int] = {}
    for img in rows.scalars().all():
        anns_payload = (img.annotations or {}).get("bboxes") if img.annotations else []
        normalized: list[dict] = []
        for ann in anns_payload or []:
            label = str(ann.get("label") or ann.get("class_id") or "")
            if label and label not in cls_idx:
                cls_idx[label] = len(classes)
                classes.append(label)
            normalized.append(
                {
                    "class_id": cls_idx.get(label, int(ann.get("class_id") or 0)),
                    "label": label,
                    "bbox": ann.get("bbox") or [],
                }
            )
        images.append(
            ConvertedAnnotation(
                image_relpath=os.path.basename(img.file_path or ""),
                annotations=normalized,
                width=img.width,
                height=img.height,
            )
        )

    body, mime = convert_from_yolo(format_name, images, classes)
    ext = "json" if format_name.lower() == "coco" else "zip"
    return body, mime, f"{dataset.name or 'dataset'}_{format_name}.{ext}"


async def queue_auto_label(
    db: AsyncSession,
    *,
    dataset_id: UUID,
    company_id: UUID | None,
    ai_model_id: UUID,
    confidence_threshold: float = 0.35,
    redis: aioredis.Redis | None = None,
) -> dict[str, Any]:
    await get_dataset(db, dataset_id, company_id)

    model = await db.scalar(select(AIModel).where(AIModel.id == ai_model_id))
    if model is None:
        raise BadRequestException(detail="ai_model_not_found")
    if company_id is not None and model.company_id != company_id:
        raise BadRequestException(detail="ai_model_not_in_tenant")
    if not model.file_path:
        raise BadRequestException(detail="ai_model_has_no_file_path")

    pending_count = (
        await db.scalar(
            select(func.count(DatasetImage.id)).where(
                DatasetImage.dataset_id == dataset_id,
                DatasetImage.annotations.is_(None),
            )
        )
        or 0
    )

    job_id = uuid_mod.uuid4().hex
    payload = {
        "action": "auto_label",
        "job_id": job_id,
        "dataset_id": str(dataset_id),
        "company_id": str(company_id) if company_id else None,
        "ai_model_id": str(ai_model_id),
        "model_path": model.file_path,
        "model_type": model.model_type,
        "confidence_threshold": float(confidence_threshold),
    }
    if redis is not None:
        try:
            await redis.rpush(AUTO_LABEL_QUEUE_KEY, json.dumps(payload))
        except Exception:
            logger.exception(
                "Failed to enqueue auto-label job for dataset %s", dataset_id
            )

    return {"job_id": job_id, "status": "queued", "queued": int(pending_count)}
