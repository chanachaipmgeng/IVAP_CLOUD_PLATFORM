"""
Seed script to create the first superadmin user.

Usage:
    cd backend
    python -m scripts.seed

Environment variables read from .env file.
"""

import asyncio
import getpass
import sys
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.models.user import User, UserRole

import app.models  # noqa: F401 — ensure all models are registered


async def seed_superadmin() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    print("=" * 50)
    print("  IVAP Cloud Platform — Superadmin Setup")
    print("=" * 50)
    print()

    email = input("Superadmin email: ").strip()
    if not email:
        print("Error: Email is required")
        sys.exit(1)

    full_name = input("Full name: ").strip()
    if not full_name:
        full_name = "Super Admin"

    password = getpass.getpass("Password (min 8 chars): ")
    if len(password) < 8:
        print("Error: Password must be at least 8 characters")
        sys.exit(1)

    password_confirm = getpass.getpass("Confirm password: ")
    if password != password_confirm:
        print("Error: Passwords do not match")
        sys.exit(1)

    async with session_factory() as db:
        result = await db.execute(
            select(User).where(User.email == email, User.company_id.is_(None))
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"\nSuperadmin with email '{email}' already exists.")
            update = input("Update password? (y/N): ").strip().lower()
            if update == "y":
                existing.hashed_password = hash_password(password)
                await db.commit()
                print("Password updated successfully.")
            else:
                print("No changes made.")
            return

        user = User(
            id=uuid4(),
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            role=UserRole.SUPERADMIN.value,
            company_id=None,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        print()
        print("Superadmin created successfully!")
        print(f"  ID:    {user.id}")
        print(f"  Email: {user.email}")
        print(f"  Name:  {user.full_name}")
        print(f"  Role:  {user.role}")
        print()

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_superadmin())
