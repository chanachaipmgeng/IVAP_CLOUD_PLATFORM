"""ClickHouse analytics client (Phase 6 plan).

ออกแบบให้ใช้กับ heatmap range > 7 วัน — เร็วกว่า PostgreSQL MV หลายเท่า
เพราะ ClickHouse compress + columnar + vectorized scan.

Feature flag:
    ENABLE_CLICKHOUSE_ANALYTICS=1
    CLICKHOUSE_HOST=clickhouse
    CLICKHOUSE_PORT=8123
    CLICKHOUSE_USER=ai_vision_user
    CLICKHOUSE_PASSWORD=ai_vision_pass

ถ้า ``clickhouse-connect`` ไม่ติดตั้ง หรือ ClickHouse ไม่พร้อม:
    - is_enabled() → False
    - query_heatmap_long_range() → None → caller fallback ไป PG MV
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any
from uuid import UUID

logger = logging.getLogger(__name__)


def is_enabled() -> bool:
    return os.environ.get("ENABLE_CLICKHOUSE_ANALYTICS", "0") == "1"


_client_singleton: Any = None


def _get_client() -> Any:
    global _client_singleton
    if not is_enabled():
        return None
    if _client_singleton is not None:
        return _client_singleton
    try:
        import clickhouse_connect  # type: ignore
    except Exception as e:
        logger.warning(
            "clickhouse-connect not installed: %s — disable ClickHouse analytics", e
        )
        return None
    try:
        _client_singleton = clickhouse_connect.get_client(
            host=os.environ.get("CLICKHOUSE_HOST", "clickhouse"),
            port=int(os.environ.get("CLICKHOUSE_PORT", "8123")),
            username=os.environ.get("CLICKHOUSE_USER", "ai_vision_user"),
            password=os.environ.get("CLICKHOUSE_PASSWORD", "ai_vision_pass"),
            database=os.environ.get("CLICKHOUSE_DB", "ai_vision"),
        )
        logger.info("ClickHouse client connected")
        return _client_singleton
    except Exception:
        logger.exception("ClickHouse client init failed — disabling")
        return None


def query_heatmap_long_range(
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    camera_id: UUID | None,
) -> dict[str, Any] | None:
    """Query heatmap data จาก ``ai_vision.events_heatmap_daily`` (ClickHouse).

    คืน ``None`` ถ้า ClickHouse ไม่พร้อม / ไม่เปิด flag — caller จะ fallback.
    """
    client = _get_client()
    if client is None:
        return None

    where_parts: list[str] = []
    params: dict[str, Any] = {}
    if cid is not None:
        where_parts.append("company_id = {cid:UUID}")
        params["cid"] = str(cid)
    if camera_id is not None:
        where_parts.append("camera_id = {camid:UUID}")
        params["camid"] = str(camera_id)
    if start_date is not None:
        where_parts.append("day >= {sd:Date}")
        params["sd"] = start_date.date()
    if end_date is not None:
        where_parts.append("day <= {ed:Date}")
        params["ed"] = end_date.date()

    where_clause = " AND ".join(where_parts) if where_parts else "1"
    # S608: only static, code-owned predicates are interpolated; every value is
    # passed through ClickHouse server-side `{name:Type}` bound parameters.
    sql = f"""
        SELECT
            col,
            row_idx,
            countMerge(cnt_state) AS cnt
        FROM ai_vision.events_heatmap_daily
        WHERE {where_clause}
        GROUP BY col, row_idx
        ORDER BY cnt DESC
    """  # noqa: S608

    try:
        result = client.query(sql, parameters=params)
        rows = result.result_rows
    except Exception:
        logger.exception("ClickHouse heatmap query failed")
        return None

    cells = [{"col": int(r[0]), "row": int(r[1]), "count": int(r[2])} for r in rows]
    max_count = max((c["count"] for c in cells), default=0)
    return {
        "grid_size": 20,
        "cells": cells,
        "max_count": max_count,
        "source": "clickhouse",
    }
