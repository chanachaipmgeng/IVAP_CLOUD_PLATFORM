import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_create_location(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "Building A",
            "address": "123 Main St",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Building A"


@pytest.mark.asyncio
async def test_list_locations(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "Warehouse",
            "company_id": str(test_company.id),
        },
    )
    response = await client.get("/api/v1/locations", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) >= 1


@pytest.mark.asyncio
async def test_update_location(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "Old Name",
            "company_id": str(test_company.id),
        },
    )
    loc_id = create.json()["id"]
    response = await client.put(
        f"/api/v1/locations/{loc_id}", headers=headers, json={"name": "New Name"}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


@pytest.mark.asyncio
async def test_delete_location(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "To Delete",
            "company_id": str(test_company.id),
        },
    )
    loc_id = create.json()["id"]
    response = await client.delete(f"/api/v1/locations/{loc_id}", headers=headers)
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_normal_user_cannot_create_location(
    client: AsyncClient, normal_user: User, test_company
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "Blocked",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_location_with_geo_coordinates(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={
            "name": "Bangkok HQ",
            "address": "Pathum Wan",
            "company_id": str(test_company.id),
            "latitude": 13.7563,
            "longitude": 100.5018,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["latitude"] == pytest.approx(13.7563)
    assert data["longitude"] == pytest.approx(100.5018)


@pytest.mark.asyncio
async def test_update_location_geo_coordinates(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/locations",
        headers=headers,
        json={"name": "No Pin", "company_id": str(test_company.id)},
    )
    loc_id = create.json()["id"]
    response = await client.put(
        f"/api/v1/locations/{loc_id}",
        headers=headers,
        json={"latitude": 13.81, "longitude": 100.56},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["latitude"] == pytest.approx(13.81)
    assert data["longitude"] == pytest.approx(100.56)
