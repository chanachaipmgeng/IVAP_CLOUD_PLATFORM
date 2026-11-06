"""Tenant AI model list enrichment (file_exists, runtime_ready)."""

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.vision import AIModel
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_ai_models_includes_file_exists_and_runtime_ready(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
    tmp_path,
    monkeypatch,
):
    from app.utils import model_files as mf

    p = tmp_path / "ready.pt"
    p.write_text("x")
    monkeypatch.setattr(mf, "_REPO_MODELS_DIR", tmp_path)

    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="ReadyModel",
        model_type="yolov8",
        file_path="/app/models_store/ready.pt",
        version="1",
        is_active=True,
    )
    missing = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="MissingFile",
        model_type="yolov8",
        file_path="/app/models_store/gone.pt",
        version="1",
        is_active=True,
    )
    db_session.add_all([mdl, missing])
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/ai-models", headers=headers)
    assert r.status_code == 200
    rows = {item["name"]: item for item in r.json()}
    assert rows["ReadyModel"]["file_exists"] is True
    assert rows["ReadyModel"]["runtime_ready"] is True
    assert rows["MissingFile"]["file_exists"] is False
    assert rows["MissingFile"]["runtime_ready"] is False
