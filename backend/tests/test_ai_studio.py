import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.models.user import User
from app.models.ai_studio import Dataset
from app.models.tenant import Company
from tests.conftest import get_auth_headers


async def _create_dataset(db_session: AsyncSession, company: Company) -> Dataset:
    ds = Dataset(
        id=uuid4(),
        company_id=company.id,
        name="Test Dataset",
        description="For testing",
        category="object_detection",
        image_count=0,
        status="ready",
    )
    db_session.add(ds)
    await db_session.commit()
    await db_session.refresh(ds)
    return ds


# ── Datasets ──

@pytest.mark.asyncio
async def test_create_dataset(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "My Dataset", "category": "safety"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Dataset"
    assert data["company_id"] is not None


@pytest.mark.asyncio
async def test_list_datasets(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-studio/datasets", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_dataset_detail(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.get(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Test Dataset"


@pytest.mark.asyncio
async def test_delete_dataset(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    ds = await _create_dataset(db_session, test_company)
    headers = get_auth_headers(company_admin_user)
    response = await client.delete(f"/api/v1/ai-studio/datasets/{ds.id}", headers=headers)
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_create_dataset_forbidden_for_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/ai-studio/datasets",
        headers=headers,
        json={"name": "Blocked"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_dataset_no_auth(client: AsyncClient):
    response = await client.post(
        "/api/v1/ai-studio/datasets", json={"name": "No Auth"}
    )
    assert response.status_code == 401


# ── Training Jobs ──

@pytest.mark.asyncio
async def test_list_training_jobs(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-studio/train", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_list_training_jobs_no_auth(client: AsyncClient):
    response = await client.get("/api/v1/ai-studio/train")
    assert response.status_code == 401
