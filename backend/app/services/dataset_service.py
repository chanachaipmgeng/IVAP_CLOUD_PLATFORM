import asyncio
import io
import os
import re
import shutil
import stat
import uuid as uuid_mod
import zipfile
from functools import partial
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.ai_studio import Dataset, DatasetImage
from app.schemas.ai_studio_schema import DatasetCreate

DATASETS_DIR = os.environ.get("DATASETS_DIR", "/app/datasets")
DATASET_ZIP_MAX_BYTES = int(os.environ.get("DATASET_ZIP_MAX_BYTES", str(500 * 1024 * 1024)))
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


async def create_dataset(
    db: AsyncSession, data: DatasetCreate, company_id: UUID
) -> Dataset:
    storage = os.path.join(DATASETS_DIR, str(company_id), uuid_mod.uuid4().hex[:12])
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


async def list_datasets(
    db: AsyncSession, company_id: UUID | None
) -> list[Dataset]:
    stmt = select(Dataset)
    if company_id is not None:
        stmt = stmt.where(Dataset.company_id == company_id)
    stmt = stmt.order_by(Dataset.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> Dataset:
    stmt = select(Dataset).options(selectinload(Dataset.images)).where(Dataset.id == dataset_id)
    if company_id is not None:
        stmt = stmt.where(Dataset.company_id == company_id)
    result = await db.execute(stmt)
    dataset = result.scalar_one_or_none()
    if dataset is None:
        raise NotFoundException(detail="Dataset not found")
    return dataset


async def delete_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None
) -> None:
    dataset = await get_dataset(db, dataset_id, company_id)
    await db.delete(dataset)
    await db.flush()


async def add_images_to_dataset(
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None, files: list
) -> list[DatasetImage]:
    dataset = await get_dataset(db, dataset_id, company_id)
    images_dir = os.path.join(dataset.storage_path or DATASETS_DIR, "images")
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
        if "__MACOSX" in dirpath.replace("\\", "/"):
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
    ]
    for dirpath, _, filenames in os.walk(root):
        if "__MACOSX" in dirpath.replace("\\", "/"):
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
        raise BadRequestException(detail="ZIP file too large")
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
    db: AsyncSession, dataset_id: UUID, company_id: UUID | None, file_bytes: bytes
) -> tuple[int, int]:
    """Replace dataset storage with ZIP contents; clear DatasetImage rows. Returns (files_written, image_count)."""
    dataset = await get_dataset(db, dataset_id, company_id)
    root = dataset.storage_path
    if not root:
        raise BadRequestException(detail="Dataset has no storage path")

    loop = asyncio.get_running_loop()
    try:
        n_files = await loop.run_in_executor(
            None, partial(extract_yolo_zip_bytes, root, file_bytes)
        )
    except BadRequestException:
        raise
    except zipfile.BadZipFile:
        raise BadRequestException(detail="Corrupt ZIP archive") from None

    await db.execute(delete(DatasetImage).where(DatasetImage.dataset_id == dataset_id))
    dataset.image_count = _count_images_under(os.path.abspath(root))
    dataset.status = "ready"
    await db.flush()
    await db.refresh(dataset)
    return n_files, dataset.image_count
