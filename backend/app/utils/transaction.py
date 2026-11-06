"""
Transaction management utilities – context managers for safe commit /
rollback / savepoint handling.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


@asynccontextmanager
async def transaction(db: AsyncSession) -> AsyncGenerator[AsyncSession, None]:
    """
    Auto-commit on success, rollback on exception.

    Usage::

        async with transaction(db) as session:
            await session.execute(...)
    """
    try:
        yield db
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.error("Transaction rolled back: %s", exc)
        raise


@asynccontextmanager
async def nested_transaction(db: AsyncSession) -> AsyncGenerator[AsyncSession, None]:
    """
    Savepoint-based nested transaction.  If the inner block fails only the
    savepoint is rolled back; the outer transaction can continue.
    """
    savepoint = await db.begin_nested()
    try:
        yield db
        await savepoint.commit()
    except Exception as exc:
        await savepoint.rollback()
        logger.debug("Savepoint rolled back: %s", exc)
        raise
