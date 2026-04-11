import os
import uuid as uuid_mod
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ForbiddenException
from app.models.ai_studio import Dataset, DatasetImage
from app.schemas.ai_studio_schema import DatasetCreate

DATASETS_DIR = os.environ.get("DATASETS_DIR", "/app/datasets")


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
