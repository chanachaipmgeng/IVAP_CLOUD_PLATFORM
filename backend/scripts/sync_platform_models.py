import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.tenant import Company
from app.services.tenant_provision_service import provision_starter_models
import app.models  # noqa: F401

async def main():
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    print("Syncing platform starter models to all companies...")
    async with session_factory() as db:
        result = await db.execute(select(Company.id, Company.name))
        companies = result.all()
        print(f"Found {len(companies)} companies.")
        
        for c_id, c_name in companies:
            print(f"Provisioning models for '{c_name}' (ID: {c_id})...")
            await provision_starter_models(db, c_id)
            
        await db.commit()
    print("Done!")
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(main())
