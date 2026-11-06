import json

import pytest
from httpx import AsyncClient

from app.core.worker_redis_keys import WORKER_CONTROL_CHANNEL, worker_reload_result_key
from app.main import app
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_worker_stats_requires_auth(client: AsyncClient):
    r = await client.get("/api/v1/worker/stats")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_worker_reload_models_requires_auth(client: AsyncClient):
    r = await client.post("/api/v1/worker/reload-models")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_worker_reload_results_requires_auth(client: AsyncClient):
    r = await client.get("/api/v1/worker/reload-results")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_worker_stats_returns_heartbeat_payloads(
    client: AsyncClient,
    company_admin_user,
):
    redis = app.state.redis
    await redis.set(
        "ai_vision:worker_heartbeat:unit-test-worker",
        json.dumps(
            {
                "worker_id": "unit-test-worker",
                "active_pipelines": 0,
                "rss_mb": 128.5,
            },
        ),
    )
    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/worker/stats", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert "workers" in data
    ids = {w.get("worker_id") for w in data["workers"]}
    assert "unit-test-worker" in ids


@pytest.mark.asyncio
async def test_worker_reload_models_publishes_to_redis(
    client: AsyncClient,
    company_admin_user,
):
    redis = app.state.redis
    ch = WORKER_CONTROL_CHANNEL
    await redis.delete(f"_pub:{ch}")
    headers = get_auth_headers(company_admin_user)
    r = await client.post("/api/v1/worker/reload-models", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body.get("published") == 1
    assert body.get("channel") == ch
    log = redis._data.get(f"_pub:{ch}")
    assert isinstance(log, list) and log
    raw = log[-1]
    s = raw.decode() if isinstance(raw, bytes) else raw
    assert json.loads(s).get("action") == "reload_models"


@pytest.mark.asyncio
async def test_worker_reload_results_returns_rows(
    client: AsyncClient,
    company_admin_user,
):
    redis = app.state.redis
    k = worker_reload_result_key("test-wid")
    await redis.set(
        k,
        json.dumps(
            {"worker_id": "test-wid", "result": "reloaded", "timestamp": 1700000000.0},
            separators=(",", ":"),
        ),
    )
    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/worker/reload-results", headers=headers)
    assert r.status_code == 200
    rows = r.json().get("results", [])
    assert any(
        row.get("worker_id") == "test-wid" and row.get("result") == "reloaded"
        for row in rows
    )
