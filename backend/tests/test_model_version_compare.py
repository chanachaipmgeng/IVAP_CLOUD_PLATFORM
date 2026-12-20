"""Core version compare for one tenant model key."""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.vision import AIModel, AIModelVersion
from app.services import ai_core_registry
from tests.conftest import get_auth_headers


async def _model_with_versions(
    db_session: AsyncSession, company_id, *, versions: list[tuple[str, bool]]
) -> AIModel:
    model = AIModel(
        id=uuid4(),
        company_id=company_id,
        name="CompareModel",
        model_type="yolov8",
        file_path="/app/models_store/compare.pt",
        version=next(label for label, current in versions if current),
        config={},
    )
    db_session.add(model)
    await db_session.flush()
    for label, current in versions:
        db_session.add(
            AIModelVersion(
                ai_model_id=model.id,
                version_label=label,
                file_path=f"/app/models_store/{label}.pt",
                is_current=current,
            )
        )
    await db_session.commit()
    return model


@pytest.mark.asyncio
async def test_version_compare_reports_registry_disabled(
    client: AsyncClient,
    company_admin_user: User,
    test_company,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()
    model = await _model_with_versions(
        db_session, test_company.id, versions=[("v1", False), ("v2", True)]
    )
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-models/{model.id}/versions/compare", headers=headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is False
    assert body["reason"] == "registry_disabled"


@pytest.mark.asyncio
async def test_version_compare_needs_two_versions(
    client: AsyncClient,
    company_admin_user: User,
    test_company,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    from app.core.config import get_settings

    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()
    model = await _model_with_versions(
        db_session, test_company.id, versions=[("v1", True)]
    )
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-models/{model.id}/versions/compare", headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["reason"] == "need_two_versions"


@pytest.mark.asyncio
async def test_version_compare_returns_core_scores(
    client: AsyncClient,
    company_admin_user: User,
    test_company,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    from app.core.config import get_settings

    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()

    async def _fake_compare(model_key, candidate, **kwargs):
        assert candidate == "v2"
        assert kwargs.get("baseline") == "v1"
        return {
            "compareId": "cmp-1",
            "candidateVersion": "v2",
            "baselineVersion": "v1",
            "candidateScore": 0.71,
            "baselineScore": 0.64,
            "delta": 0.07,
            "passed": True,
            "metric": "mAP50-95",
            "status": "completed",
            "synthetic": True,
        }

    monkeypatch.setattr(ai_core_registry, "compare_model_versions", _fake_compare)
    model = await _model_with_versions(
        db_session, test_company.id, versions=[("v1", True), ("v2", False)]
    )
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/ai-models/{model.id}/versions/compare", headers=headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is True
    assert body["candidate_score"] == 0.71
    assert body["baseline_score"] == 0.64
    assert body["passed"] is True
