"""API key rotation with grace window."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.services.api_key_service import ApiKeyService
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_rotate_api_key_grace(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/api-keys",
        headers=headers,
        json={"name": "Rotate Me", "scopes": ["scim"]},
    )
    assert create.status_code == 201
    key_id = create.json()["id"]
    old_raw = create.json()["raw_key"]

    rotate = await client.post(
        f"/api/v1/api-keys/{key_id}/rotate",
        headers=headers,
        json={"grace_seconds": 3600},
    )
    assert rotate.status_code == 200, rotate.text
    new_raw = rotate.json()["raw_key"]
    assert new_raw != old_raw
    assert rotate.json()["grace_until"] is not None
    assert rotate.json()["previous_prefix"] == old_raw[:10]

    svc = ApiKeyService(db_session)
    assert await svc.validate(old_raw) is not None
    assert await svc.validate(new_raw) is not None

    # Expire grace → old key rejected
    row = await svc.validate(new_raw)
    assert row is not None
    row.grace_until = datetime.now(UTC) - timedelta(seconds=5)
    await db_session.flush()
    assert await svc.validate(old_raw) is None
    assert await svc.validate(new_raw) is not None
