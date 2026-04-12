"""
Face matcher – takes a face embedding from a video frame and performs
a pgvector cosine-distance search against enrolled users in the database.

The sync ``psycopg2`` query is wrapped with ``asyncio.run_in_executor``
so it does not block the worker's event loop.
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

_pool = None
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="face-match")


def _get_pool(database_url: str):
    """Lazy-create a sync psycopg2 connection pool."""
    global _pool
    if _pool is not None:
        return _pool

    import psycopg2
    from psycopg2 import pool as pg_pool

    sync_url = database_url.replace("postgresql+asyncpg://", "postgresql://")
    _pool = pg_pool.SimpleConnectionPool(1, 4, dsn=sync_url)
    logger.info("Face-matcher DB pool created")
    return _pool


def _match_face_sync(
    embedding: list[float] | np.ndarray,
    company_id: str,
    database_url: str,
    threshold: float = 0.6,
) -> dict[str, Any] | None:
    """Synchronous pgvector cosine-distance search (runs in thread pool)."""
    pool = _get_pool(database_url)
    conn = pool.getconn()
    try:
        vec_str = "[" + ",".join(str(float(v)) for v in embedding) + "]"
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name,
                       1 - (face_embedding <=> %s::vector) AS similarity
                FROM users
                WHERE company_id = %s::uuid
                  AND face_embedding IS NOT NULL
                ORDER BY face_embedding <=> %s::vector
                LIMIT 1
                """,
                (vec_str, company_id, vec_str),
            )
            row = cur.fetchone()
        conn.commit()

        if row is None:
            return None

        user_id, full_name, similarity = row
        if similarity < threshold:
            return None

        return {
            "user_id": str(user_id),
            "full_name": full_name,
            "similarity": round(float(similarity), 4),
        }
    except Exception:
        logger.exception("Face match query failed")
        conn.rollback()
        return None
    finally:
        pool.putconn(conn)


def match_face(
    embedding: list[float] | np.ndarray,
    company_id: str,
    database_url: str,
    threshold: float = 0.6,
) -> dict[str, Any] | None:
    """Sync wrapper kept for backward compatibility with callers that
    are not in an async context."""
    return _match_face_sync(embedding, company_id, database_url, threshold)


async def match_face_async(
    embedding: list[float] | np.ndarray,
    company_id: str,
    database_url: str,
    threshold: float = 0.6,
) -> dict[str, Any] | None:
    """Async version — offloads the blocking DB query to a thread pool
    so the worker's event loop stays responsive."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _executor,
        _match_face_sync,
        embedding,
        company_id,
        database_url,
        threshold,
    )
