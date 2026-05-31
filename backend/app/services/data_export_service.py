"""GDPR / tenant data export job registry."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.governance import DataExportJob


async def create_export_job(
    db: AsyncSession,
    *,
    company_id: UUID,
    requested_by_user_id: UUID | None,
    export_type: str,
    filters: dict | None = None,
) -> DataExportJob:
    row = DataExportJob(
        id=uuid4(),
        company_id=company_id,
        requested_by_user_id=requested_by_user_id,
        export_type=export_type,
        status="pending",
        filter=filters,
    )
    db.add(row)
    await db.flush()
    return row


async def list_export_jobs(
    db: AsyncSession,
    company_id: UUID,
    *,
    limit: int = 50,
) -> list[DataExportJob]:
    result = await db.execute(
        select(DataExportJob)
        .where(DataExportJob.company_id == company_id)
        .order_by(DataExportJob.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_export_job(
    db: AsyncSession,
    job_id: UUID,
    company_id: UUID,
) -> DataExportJob:
    result = await db.execute(
        select(DataExportJob).where(
            DataExportJob.id == job_id,
            DataExportJob.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Export job not found")
    return row


async def mark_export_running(db: AsyncSession, job: DataExportJob) -> DataExportJob:
    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    await db.flush()
    return job


async def mark_export_completed(
    db: AsyncSession,
    job: DataExportJob,
    *,
    file_path: str | None = None,
    error_message: str | None = None,
) -> DataExportJob:
    job.completed_at = datetime.now(timezone.utc)
    if error_message:
        job.status = "failed"
        job.error_message = error_message
    else:
        job.status = "completed"
        job.file_path = file_path
    await db.flush()
    return job
