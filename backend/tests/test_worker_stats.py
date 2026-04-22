import json

import pytest
from httpx import AsyncClient

from app.main import app
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_worker_stats_requires_auth(client: AsyncClient):
    r = await client.get("/api/v1/worker/stats")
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
