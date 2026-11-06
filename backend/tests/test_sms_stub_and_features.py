"""SMS stub honesty + SystemFeatures bridge fields."""

import pytest
from httpx import AsyncClient

from app.api.v1.endpoints import system_features as sf
from app.services.notification_providers import SMSProvider
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_sms_stub_fails_closed():
    r = await SMSProvider().send("+66123456789", "subj", "body")
    assert r["success"] is False
    assert r["provider"] == "sms"
    assert "not configured" in r["error"].lower()


def test_system_features_includes_studio_and_sms(monkeypatch):
    monkeypatch.setenv("ENABLE_AI_STUDIO", "0")
    monkeypatch.setenv("ENABLE_SMS_GATEWAY", "0")
    monkeypatch.setenv("ENABLE_FACE_RECOGNITION", "1")
    monkeypatch.setenv("ENABLE_TRAINING", "0")
    feats = sf.build_system_features()
    assert feats.ai_studio is False
    assert feats.sms_gateway is False
    assert feats.face_recognition is True
    assert feats.training is False


@pytest.mark.asyncio
async def test_system_features_http_exposes_new_flags(
    client: AsyncClient, company_admin_user
):
    headers = get_auth_headers(company_admin_user)
    res = await client.get("/api/v1/system/features", headers=headers)
    assert res.status_code == 200
    data = res.json()
    for key in ("ai_studio", "face_recognition", "training", "sms_gateway"):
        assert key in data
