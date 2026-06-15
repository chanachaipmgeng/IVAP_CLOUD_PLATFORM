import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.vision import AIModel
from app.core.platform_models import PLATFORM_MODEL_CATALOG
from tests.conftest import get_auth_headers

@pytest.mark.asyncio
async def test_tenant_provision_on_company_creation(
    client: AsyncClient,
    superadmin_user,
    db_session,
):
    headers = get_auth_headers(superadmin_user)
    
    # Create a new company via superadmin API
    payload = {
        "name": "Provisioned Company",
        "slug": "prov-co",
        "description": "Company with auto-provisioned models"
    }
    
    r = await client.post(
        "/api/v1/superadmin/companies",
        json=payload,
        headers=headers,
    )
    assert r.status_code == 201, r.text
    company_data = r.json()
    company_id = company_data["id"]

    # Verify models were provisioned
    result = await db_session.execute(
        select(AIModel).where(AIModel.company_id == company_id)
    )
    models = result.scalars().all()
    
    assert len(models) == len(PLATFORM_MODEL_CATALOG)
    
    provisioned_paths = {m.file_path for m in models}
    catalog_paths = {m["file_path"] for m in PLATFORM_MODEL_CATALOG}
    assert provisioned_paths == catalog_paths

    # Test idempotency using the service directly
    from app.services.tenant_provision_service import provision_starter_models
    import uuid
    await provision_starter_models(db_session, uuid.UUID(company_id))
    
    # It should still have the same number of models
    result2 = await db_session.execute(
        select(AIModel).where(AIModel.company_id == company_id)
    )
    models2 = result2.scalars().all()
    assert len(models2) == len(PLATFORM_MODEL_CATALOG)
