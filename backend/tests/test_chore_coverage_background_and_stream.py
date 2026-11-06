"""Coverage: heatmap/partition maintenance, stream_ping branches, integration_mapper."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import events_partition_maintenance as epm
from app.services import heatmap_mv_refresh, integration_mapper
from app.utils import stream_ping


@pytest.mark.asyncio
async def test_heatmap_mv_refresh_disabled_returns_parked_task():
    with patch.dict("os.environ", {"ENABLE_HEATMAP_MV_REFRESH": "0"}):
        t = await heatmap_mv_refresh.start_heatmap_mv_refresh()
        assert t.get_name() == "heatmap-mv-refresh-disabled"
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t


@pytest.mark.asyncio
async def test_heatmap_mv_refresh_once_concurrent_then_fallback():
    class _Conn:
        dialect = MagicMock()
        dialect.name = "postgresql"

    phase = {"concurrent_failed": False}

    class _DB:
        def __init__(self):
            self.committed = 0
            self.rollbacks = 0

        async def connection(self):
            return _Conn()

        async def execute(self, stmt):
            sql = getattr(stmt, "text", str(stmt))
            if "pg_matviews" in sql:
                return MagicMock(scalar=lambda: 1)
            if "CONCURRENTLY" in sql:
                if not phase["concurrent_failed"]:
                    phase["concurrent_failed"] = True
                    raise RuntimeError("concurrent not ready")
                return MagicMock()
            if "REFRESH MATERIALIZED VIEW events_heatmap_daily" in sql:
                return MagicMock()
            return MagicMock()

        async def commit(self):
            self.committed += 1

        async def rollback(self):
            self.rollbacks += 1

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    db = _DB()
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=db)
    ctx.__aexit__ = AsyncMock(return_value=None)

    with patch("app.services.heatmap_mv_refresh.AsyncSessionLocal", return_value=ctx):
        await heatmap_mv_refresh._refresh_once()

    assert db.committed >= 1
    assert db.rollbacks >= 1


@pytest.mark.asyncio
async def test_events_partition_maintenance_disabled_returns_parked_task():
    with patch.dict("os.environ", {"ENABLE_EVENTS_PARTITION_MAINTENANCE": "0"}):
        t = await epm.start_events_partition_maintenance()
        assert t.get_name() == "events-partition-maintenance-disabled"
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t


@pytest.mark.asyncio
async def test_events_partition_ensure_creates_when_partition_missing(monkeypatch):
    monkeypatch.setattr(epm, "LOOKAHEAD_MONTHS", 1)

    class _Conn:
        dialect = MagicMock()
        dialect.name = "postgresql"

    class _DB:
        async def connection(self):
            return _Conn()

        async def execute(self, stmt, *_args, **_kwargs):
            sql = getattr(stmt, "text", str(stmt))

            class _R:
                def __init__(self, val):
                    self._val = val

                def scalar(self):
                    return self._val

            if "pg_partitioned_table" in sql:
                return _R(1)
            if "pg_class WHERE relname" in sql:
                return _R(None)
            return _R(None)

        async def commit(self):
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    db = _DB()
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=db)
    ctx.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.events_partition_maintenance.AsyncSessionLocal", return_value=ctx
    ):
        created = await epm._ensure_monthly_partitions()

    assert created >= 1


@pytest.mark.asyncio
async def test_stream_ping_rtsp_malformed_status_line():
    async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        await reader.read(4096)
        writer.write(b"NOT RTSP\r\n")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        result = await stream_ping.check_stream_reachability(
            f"rtsp://127.0.0.1:{port}/x", timeout=3.0
        )
    finally:
        server.close()
        await server.wait_closed()

    assert result["online"] is False
    assert result.get("error") == "rtsp_no_response"


@pytest.mark.asyncio
async def test_stream_ping_tcp_branch_success(monkeypatch):
    writer = MagicMock()
    writer.close = MagicMock()
    writer.wait_closed = AsyncMock()

    async def fake_open_connection(*_a, **_k):
        r = asyncio.StreamReader()
        return r, writer

    monkeypatch.setattr(asyncio, "open_connection", fake_open_connection)
    monkeypatch.setattr(stream_ping, "_close_writer", AsyncMock())

    out = await stream_ping.check_stream_reachability(
        "mqtt://127.0.0.1:9999/x", protocol="mqtt"
    )
    assert out["online"] is True
    assert out["check"] == "tcp"


@pytest.mark.asyncio
async def test_stream_ping_tcp_open_connection_timeout(monkeypatch):
    async def fake_open_connection(*_a, **_k):
        raise TimeoutError()

    monkeypatch.setattr(asyncio, "open_connection", fake_open_connection)
    out = await stream_ping.check_stream_reachability(
        "mqtt://192.0.2.1:8883/x", protocol="mqtt", timeout=0.1
    )
    assert out["online"] is False
    assert out.get("error") == "tcp_failed"


@pytest.mark.asyncio
async def test_stream_ping_rtsp_open_connection_oserror(monkeypatch):
    async def fake_open_connection(*_a, **_k):
        raise OSError("nope")

    monkeypatch.setattr(asyncio, "open_connection", fake_open_connection)
    out = await stream_ping.check_stream_reachability("rtsp://127.0.0.1:1/x", timeout=1)
    assert out["online"] is False
    assert out.get("error") == "tcp_failed"


@pytest.mark.asyncio
async def test_stream_ping_http_head_timeout_in_body(monkeypatch):
    async def fake_open_connection(*_a, **_k):
        reader = MagicMock()
        reader.readline = AsyncMock(side_effect=TimeoutError())
        writer = MagicMock()
        writer.write = MagicMock()
        writer.drain = AsyncMock()
        return reader, writer

    monkeypatch.setattr(asyncio, "open_connection", fake_open_connection)
    monkeypatch.setattr(stream_ping, "_close_writer", AsyncMock())

    out = await stream_ping.check_stream_reachability(
        "http://127.0.0.1:9999/", timeout=2.0
    )
    assert out["online"] is False


def test_parse_endpoint_rtmp_default_port():
    h, p, s = stream_ping._parse_endpoint("rtmp://cam/stream", "rtmp")
    assert h == "cam"
    assert p == 1935
    assert s == "rtmp"


def test_rtsp_request_uri_strips_credentials():
    from urllib.parse import urlparse

    u = "rtsp://user:pass@host:554/path?x=1"
    parsed = urlparse(u)
    assert stream_ping._rtsp_request_uri(u, parsed) == "rtsp://host:554/path?x=1"


def test_basic_auth_header_empty_user():
    from urllib.parse import urlparse

    parsed = urlparse("rtsp://host/stream")
    assert stream_ping._basic_auth_header(parsed) == ""


def test_integration_mapper_branches():
    base = {"a": 1, "b": {"c": 2}}
    assert integration_mapper.resolve_mapping_value(base, 99) is None
    assert integration_mapper.resolve_mapping_value(base, {"first_of": ["x", "a"]}) == 1
    assert (
        integration_mapper.resolve_mapping_value(
            base, {"concat": [{"const": "["}, "b.c", {"const": "]"}]}
        )
        == "[2]"
    )
    mapped = integration_mapper.apply_mapping_profile(
        base, {"field_map": {"z": {"op": "now_iso"}}}
    )
    assert "T" in mapped["z"]


def test_effective_field_map_non_dict():
    assert integration_mapper.effective_field_map(None) == {}
    assert integration_mapper.effective_field_map("x") == {}  # type: ignore[arg-type]


def test_set_path_empty_parts_is_noop():
    d = {"a": 1}
    integration_mapper._set_path(d, "", "x")
    assert d == {"a": 1}
