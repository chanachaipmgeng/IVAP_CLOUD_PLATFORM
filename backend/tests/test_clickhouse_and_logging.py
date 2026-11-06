"""ClickHouse flag-off path + structured logging formatter."""

from __future__ import annotations

import json
import logging
from uuid import uuid4

from app.services import clickhouse_client as ch
from app.utils.logging import StructuredFormatter, setup_structured_logging


def test_clickhouse_disabled(monkeypatch):
    monkeypatch.setenv("ENABLE_CLICKHOUSE_ANALYTICS", "0")
    ch._client_singleton = None
    assert ch.is_enabled() is False
    assert ch._get_client() is None
    assert (
        ch.query_heatmap_long_range(
            uuid4(), start_date=None, end_date=None, camera_id=None
        )
        is None
    )


def test_structured_formatter_and_setup(monkeypatch):
    monkeypatch.setenv("LOG_PII_MASKING", "0")
    fmt = StructuredFormatter()
    record = logging.LogRecord(
        name="t",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    record.request_id = "r1"
    payload = json.loads(fmt.format(record))
    assert payload["message"] == "hello world"
    assert payload["request_id"] == "r1"

    root = setup_structured_logging(level=logging.WARNING, json_format=True)
    assert root.level == logging.WARNING
    setup_structured_logging(level=logging.INFO, json_format=False)
