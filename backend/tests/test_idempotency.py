"""Idempotency-Key middleware (Phase D3).

A repeated mutating request carrying the same Idempotency-Key replays the first
response instead of producing a second side effect.
"""

import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_repeated_key_replays_first_response(
    client: AsyncClient, company_admin_user: User
):
    headers = {**get_auth_headers(company_admin_user), "Idempotency-Key": "abc-123"}

    first = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Idem Key"}
    )
    assert first.status_code == 201
    second = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Idem Key"}
    )
    assert second.status_code == 201

    # Same resource returned (no second key minted) + replay marker on the retry.
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["raw_key"] == second.json()["raw_key"]
    assert second.headers.get("Idempotency-Replayed") == "true"
    assert first.headers.get("Idempotency-Replayed") is None


@pytest.mark.asyncio
async def test_different_keys_are_independent(
    client: AsyncClient, company_admin_user: User
):
    base = get_auth_headers(company_admin_user)
    a = await client.post(
        "/api/v1/api-keys",
        headers={**base, "Idempotency-Key": "k1"},
        json={"name": "A"},
    )
    b = await client.post(
        "/api/v1/api-keys",
        headers={**base, "Idempotency-Key": "k2"},
        json={"name": "B"},
    )
    assert a.json()["id"] != b.json()["id"]


@pytest.mark.asyncio
async def test_no_key_means_no_idempotency(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    a = await client.post("/api/v1/api-keys", headers=headers, json={"name": "X"})
    b = await client.post("/api/v1/api-keys", headers=headers, json={"name": "X"})
    # Without a key, each request is a distinct create.
    assert a.json()["id"] != b.json()["id"]
