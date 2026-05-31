"""Idempotent RBAC backfill — seed roles + sync user_role_assignments for all tenants."""

from __future__ import annotations

import asyncio
import logging

from app.db.session import AsyncSessionLocal
from app.services import rbac_service

logger = logging.getLogger(__name__)


async def _run() -> None:
    async with AsyncSessionLocal() as db:
        companies, users = await rbac_service.backfill_all_rbac(db)
        await db.commit()
    logger.info("RBAC backfill complete: %s companies, %s users", companies, users)
    print(f"RBAC backfill complete: {companies} companies, {users} users")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
