import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_events_empty(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/events", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_list_events_unauthorized(client: AsyncClient):
    response = await client.get("/api/v1/events")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_event_not_found(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/events/00000000-0000-0000-0000-000000000000", headers=headers)
    assert response.status_code == 404
