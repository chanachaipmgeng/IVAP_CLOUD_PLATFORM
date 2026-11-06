import asyncio
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.config import get_settings
from app.models.tenant import Company
from app.services.tenant_provision_service import provision_starter_models


async def main():
    if "--company-id" not in sys.argv:
        print("Usage: python -m scripts.provision_tenant_ppe --company-id <uuid>")
        sys.exit(1)

    try:
        idx = sys.argv.index("--company-id")
        company_id_str = sys.argv[idx + 1]
        company_id = uuid.UUID(company_id_str)
    except (ValueError, IndexError):
        print("Error: Invalid UUID provided")
        sys.exit(1)

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with session_factory() as db:
        result = await db.execute(select(Company).where(Company.id == company_id))
        company = result.scalar_one_or_none()
        if not company:
            print(f"Error: Company not found with ID {company_id}")
            sys.exit(1)

        print(f"Provisioning starter models for company '{company.name}'...")
        await provision_starter_models(db, company.id)
        await db.commit()

    print("Done!")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
