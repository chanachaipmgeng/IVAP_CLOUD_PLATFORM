"""Kafka/SSO/embedding helpers — mocks, no brokers/GPU."""

from __future__ import annotations

import io
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from app.core.exceptions import BadRequestException
from app.services import embedding_service as emb
from app.services import kafka_broker as kb
from app.services import sso_service as sso


def test_kafka_disabled_paths(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "0")
    kb._producer_singleton = None
    assert kb.is_enabled() is False
    assert kb._bootstrap()


@pytest.mark.asyncio
async def test_kafka_publish_and_close_when_disabled(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "0")
    kb._producer_singleton = None
    assert await kb.get_producer() is None
    assert await kb.publish(kb.TOPIC_EVENTS, {"a": 1}) is False
    await kb.close_producer()

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    kb._producer_singleton = None
    with patch.dict("sys.modules", {"aiokafka": None}):
        # force import failure path
        with patch(
            "builtins.__import__",
            side_effect=ImportError("no aiokafka"),
        ):
            # get_producer imports inside — easier to mock the import in function
            pass
    with patch("app.services.kafka_broker.is_enabled", return_value=True):
        with patch(
            "app.services.kafka_broker.get_producer",
            new=AsyncMock(return_value=None),
        ):
            assert await kb.publish("t", "x") is False

    producer = MagicMock()
    producer.send_and_wait = AsyncMock(return_value=True)
    producer.stop = AsyncMock()
    kb._producer_singleton = producer
    with patch(
        "app.services.kafka_broker.get_producer", AsyncMock(return_value=producer)
    ):
        assert await kb.publish("t", {"x": 1}, key="k") is True
        producer.send_and_wait.side_effect = RuntimeError("fail")
        assert await kb.publish("t", b"raw") is False
    await kb.close_producer()
    assert kb._producer_singleton is None

    assert kb._safe_json_decode(b'{"a":1}') == {"a": 1}
    assert kb._safe_json_decode(b"\xff") == b"\xff"


def test_sso_pure_helpers(monkeypatch):
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "1")
    assert sso.sso_login_enabled() is True
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "0")
    assert sso.sso_login_enabled() is False
    assert sso._email_domain("User@Example.COM") == "example.com"
    with pytest.raises(BadRequestException):
        sso._email_domain("bad")
    assert sso._provider_domains({"email_domains": ["A.com", " b.com "]}) == {
        "a.com",
        "b.com",
    }
    assert "sso_error=denied" in sso.frontend_login_error_redirect("denied")
    ok = sso.frontend_success_redirect("tok", refresh_token="r")
    assert "access_token=tok" in ok
    assert sso.oidc_redirect_uri().endswith("/auth/sso/callback")


def test_embedding_with_mocked_face_app(monkeypatch):
    emb._face_app = None
    emb._face_app_unavailable = False

    class _Face:
        def __init__(self, score, bbox, embedding):
            self.det_score = score
            self.bbox = bbox
            self.embedding = embedding

    class _App:
        def get(self, frame):
            return [_Face(0.9, np.array([0, 0, 120, 120]), np.zeros(4))]

    monkeypatch.setattr(emb, "_get_face_app", lambda: _App())
    buf = io.BytesIO()
    Image.new("RGB", (200, 200), color=(10, 20, 30)).save(buf, format="JPEG")
    vec = emb.extract_embedding(buf.getvalue())
    assert vec == [0.0, 0.0, 0.0, 0.0]
    result = emb.validate_face_image(buf.getvalue())
    assert result["valid"] is True

    class _AppLow:
        def get(self, frame):
            return [_Face(0.1, np.array([0, 0, 10, 10]), None)]

    monkeypatch.setattr(emb, "_get_face_app", lambda: _AppLow())
    assert emb.extract_embedding(buf.getvalue()) is None
    bad = emb.validate_face_image(buf.getvalue())
    assert bad["valid"] is False

    monkeypatch.setattr(emb, "_get_face_app", lambda: None)
    assert emb.extract_embedding(buf.getvalue()) is None
    assert emb.validate_face_image(b"x")["valid"] is False
    assert emb.insightface_runtime_available() is False
