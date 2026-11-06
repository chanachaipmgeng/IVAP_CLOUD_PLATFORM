import asyncio

import pytest

from app.utils.stream_ping import check_stream_reachability


@pytest.mark.asyncio
async def test_stream_ping_rtsp_describe_404():
    async def handler(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.read(4096)
        writer.write(b"RTSP/1.0 404 Not Found\r\nCSeq: 1\r\n\r\n")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        result = await check_stream_reachability(
            f"rtsp://127.0.0.1:{port}/wrong-path",
            protocol="rtsp",
            timeout=3.0,
        )
    finally:
        server.close()
        await server.wait_closed()

    assert result["online"] is False
    assert result["check"] == "rtsp_describe"
    assert result.get("error") == "rtsp_404"


@pytest.mark.asyncio
async def test_stream_ping_rtsp_describe_200():
    async def handler(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.read(4096)
        writer.write(b"RTSP/1.0 200 OK\r\nCSeq: 1\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        result = await check_stream_reachability(
            f"rtsp://127.0.0.1:{port}/live",
            protocol="rtsp",
            timeout=3.0,
        )
    finally:
        server.close()
        await server.wait_closed()

    assert result["online"] is True
    assert result["check"] == "rtsp_describe"
    assert result["latency_ms"] is not None


@pytest.mark.asyncio
async def test_stream_ping_unreachable_host():
    result = await check_stream_reachability(
        "rtsp://192.0.2.1:554/stream",
        protocol="rtsp",
        timeout=1.0,
    )
    assert result["online"] is False
    assert result.get("error") == "tcp_failed"


@pytest.mark.asyncio
async def test_stream_ping_invalid_url():
    result = await check_stream_reachability("", protocol="rtsp")
    assert result["online"] is False
    assert result.get("error") == "invalid_url"
