"""P0 cross-tenant isolation suite.

Seeds two companies with parallel resources (locations, cameras, AI models,
pipelines, events, users), then verifies as a company-A caller that:

* every tenant-scoped list endpoint returns zero company-B rows, and
* company-B resources cannot be fetched by ID.

The leak check is generic: it walks the whole JSON response and asserts no
company-B UUID (company id or any seeded resource id) appears anywhere, so new
response fields are covered automatically.
"""

from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.event import Event
from app.models.tenant import Company, Location
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from tests.conftest import get_auth_headers


def _collect_strings(node) -> set[str]:
    out: set[str] = set()
    if isinstance(node, dict):
        for v in node.values():
            out |= _collect_strings(v)
    elif isinstance(node, list):
        for v in node:
            out |= _collect_strings(v)
    elif isinstance(node, str):
        out.add(node.lower())
    return out


async def _seed_tenant(db: AsyncSession, name: str) -> dict:
    company = Company(id=uuid4(), name=name, slug=name.lower().replace(" ", "-"))
    db.add(company)
    await db.flush()

    admin = User(
        id=uuid4(),
        email=f"admin@{company.slug}.example",
        hashed_password=hash_password("password123"),
        full_name=f"{name} Admin",
        role=UserRole.COMPANY_ADMIN.value,
        company_id=company.id,
    )
    location = Location(id=uuid4(), company_id=company.id, name=f"{name} HQ")
    camera = Camera(
        id=uuid4(),
        company_id=company.id,
        name=f"{name} Cam",
        stream_url=f"rtsp://cam.{company.slug}.example/stream",
        protocol="rtsp",
    )
    model = AIModel(
        id=uuid4(),
        company_id=company.id,
        name=f"{name} Model",
        model_type="yolo",
    )
    db.add_all([admin, location, camera, model])
    await db.flush()

    pipeline = Pipeline(
        id=uuid4(),
        company_id=company.id,
        camera_id=camera.id,
        model_id=model.id,
        name=f"{name} Pipeline",
    )
    db.add(pipeline)
    await db.flush()

    event = Event(
        id=uuid4(),
        company_id=company.id,
        pipeline_id=pipeline.id,
        camera_id=camera.id,
        event_type="ppe_violation",
        payload={"marker": f"secret-{company.slug}"},
    )
    db.add(event)
    await db.commit()

    return {
        "company": company,
        "admin": admin,
        "location": location,
        "camera": camera,
        "model": model,
        "pipeline": pipeline,
        "event": event,
    }


@pytest_asyncio.fixture
async def two_tenants(db_session: AsyncSession) -> dict:
    tenant_a = await _seed_tenant(db_session, "Alpha Corp")
    tenant_b = await _seed_tenant(db_session, "Beta Corp")
    return {"a": tenant_a, "b": tenant_b}


def _tenant_b_fingerprints(tenant_b: dict) -> set[str]:
    """Every string that must never appear in a company-A response."""
    marks = {
        str(tenant_b["company"].id),
        tenant_b["admin"].email,
        f"secret-{tenant_b['company'].slug}",
    }
    for key in ("location", "camera", "model", "pipeline", "event"):
        marks.add(str(tenant_b[key].id))
    return {m.lower() for m in marks}


LIST_ENDPOINTS = [
    "/api/v1/cameras",
    "/api/v1/pipelines",
    "/api/v1/events",
    "/api/v1/locations",
    "/api/v1/users",
    "/api/v1/ai-models",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("path", LIST_ENDPOINTS)
async def test_list_endpoints_do_not_leak_other_tenant(client, two_tenants, path):
    headers = get_auth_headers(two_tenants["a"]["admin"])
    resp = await client.get(path, headers=headers)
    assert resp.status_code == 200, f"{path} → {resp.status_code}: {resp.text}"

    leaked = _collect_strings(resp.json()) & _tenant_b_fingerprints(two_tenants["b"])
    assert not leaked, f"{path} leaked company-B data: {leaked}"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", LIST_ENDPOINTS)
async def test_company_id_param_cannot_select_other_tenant(client, two_tenants, path):
    """A tenant admin passing ?company_id=<other company> must still only see
    their own data — the param is honoured for superadmins only."""
    headers = get_auth_headers(two_tenants["a"]["admin"])
    other_id = two_tenants["b"]["company"].id
    resp = await client.get(path, headers=headers, params={"company_id": str(other_id)})
    # Either reject outright or silently scope back to the caller's company.
    assert resp.status_code in (200, 400, 403), f"{path} → {resp.status_code}"
    if resp.status_code == 200:
        leaked = _collect_strings(resp.json()) & _tenant_b_fingerprints(
            two_tenants["b"]
        )
        assert not leaked, f"{path}?company_id=B leaked company-B data: {leaked}"


@pytest.mark.asyncio
async def test_get_by_id_blocks_other_tenant_resources(client, two_tenants):
    headers = get_auth_headers(two_tenants["a"]["admin"])
    b = two_tenants["b"]
    for path in (
        f"/api/v1/cameras/{b['camera'].id}",
        f"/api/v1/pipelines/{b['pipeline'].id}",
        f"/api/v1/locations/{b['location'].id}",
        f"/api/v1/events/{b['event'].id}",
        f"/api/v1/users/{b['admin'].id}",
    ):
        resp = await client.get(path, headers=headers)
        assert resp.status_code in (403, 404), (
            f"{path} returned {resp.status_code} for a cross-tenant resource"
        )


@pytest.mark.asyncio
async def test_superadmin_can_scope_to_any_company(
    client, superadmin_user, two_tenants
):
    """Sanity: the isolation above comes from tenancy rules, not broken seeds."""
    headers = get_auth_headers(superadmin_user)
    b = two_tenants["b"]
    resp = await client.get(
        "/api/v1/cameras",
        headers=headers,
        params={"company_id": str(b["company"].id)},
    )
    assert resp.status_code == 200
    found = _collect_strings(resp.json())
    assert str(b["camera"].id).lower() in found
