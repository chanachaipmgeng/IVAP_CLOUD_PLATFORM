"""SCIM 2.0 Users subset tests."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_scim_create_list_patch_with_bearer(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/scim/v2/Users",
        headers=headers,
        json={
            "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
            "userName": "scim.user@test-corp.com",
            "displayName": "SCIM User",
            "active": True,
            "roles": [{"value": "user"}],
        },
    )
    assert create.status_code == 201, create.text
    body = create.json()
    assert body["userName"] == "scim.user@test-corp.com"
    assert body["active"] is True
    uid = body["id"]

    listed = await client.get("/api/v1/scim/v2/Users", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["totalResults"] >= 1

    patched = await client.patch(
        f"/api/v1/scim/v2/Users/{uid}",
        headers=headers,
        json={
            "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
            "Operations": [{"op": "replace", "path": "active", "value": False}],
        },
    )
    assert patched.status_code == 200
    assert patched.json()["active"] is False


@pytest.mark.asyncio
async def test_scim_with_api_key(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    key_resp = await client.post(
        "/api/v1/api-keys",
        headers=headers,
        json={"name": "SCIM Key", "scopes": ["scim"]},
    )
    assert key_resp.status_code == 201
    raw = key_resp.json()["raw_key"]

    create = await client.post(
        "/api/v1/scim/v2/Users",
        headers={"X-API-Key": raw},
        json={
            "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
            "userName": "apikey.scim@test-corp.com",
            "displayName": "API Key SCIM",
            "active": True,
        },
    )
    assert create.status_code == 201, create.text


@pytest.mark.asyncio
async def test_scim_forbidden_for_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    resp = await client.get("/api/v1/scim/v2/Users", headers=headers)
    assert resp.status_code == 403
