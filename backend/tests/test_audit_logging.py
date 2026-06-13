"""Audit logging is wired into sensitive mutations (Phase A2).

Verifies that representative tenant-level actions write an ``audit_logs`` row
capturing the actor, company, resource, and action — not just login/superadmin.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.user import User
from tests.conftest import get_auth_headers


async def _actions_for(db: AsyncSession, resource_type: str) -> dict[str, AuditLog]:
    rows = (
        await db.execute(
            select(AuditLog).where(AuditLog.resource_type == resource_type)
        )
    ).scalars().all()
    return {r.action: r for r in rows}


@pytest.mark.asyncio
async def test_api_key_create_and_revoke_are_audited(
    client: AsyncClient, company_admin_user: User, db_session: AsyncSession
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Audited Key"}
    )
    assert create.status_code == 201
    key_id = create.json()["id"]

    revoke = await client.delete(f"/api/v1/api-keys/{key_id}", headers=headers)
    assert revoke.status_code == 200

    actions = await _actions_for(db_session, "api_key")
    assert "api_key.create" in actions
    assert "api_key.revoke" in actions

    created = actions["api_key.create"]
    assert created.user_id == company_admin_user.id
    assert created.company_id == company_admin_user.company_id
    assert created.resource_id == key_id


@pytest.mark.asyncio
async def test_user_create_is_audited(
    client: AsyncClient, company_admin_user: User, db_session: AsyncSession
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "audited@test-corp.com",
            "password": "securepass123",
            "full_name": "Audited User",
            "role": "user",
        },
    )
    assert resp.status_code == 201

    actions = await _actions_for(db_session, "user")
    assert "user.create" in actions
    entry = actions["user.create"]
    assert entry.user_id == company_admin_user.id
    assert entry.resource_id == resp.json()["id"]
    assert entry.after_state and entry.after_state.get("email") == "audited@test-corp.com"
