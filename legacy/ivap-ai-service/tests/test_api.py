"""
Smoke tests for IVAP AI Service endpoints.
Run with: pytest tests/ -v
"""

import io
import numpy as np
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from src.main import app
from src import config


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clear_api_key():
    """Ensure API key is empty for tests unless overridden."""
    original = config.AI_SERVICE_API_KEY
    config.AI_SERVICE_API_KEY = ""
    yield
    config.AI_SERVICE_API_KEY = original


def _make_dummy_jpeg() -> bytes:
    """Create a minimal valid JPEG in memory."""
    from PIL import Image
    buf = io.BytesIO()
    img = Image.fromarray(np.zeros((64, 64, 3), dtype=np.uint8))
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


# ------------------------------------------------------------------
# Health / info endpoints
# ------------------------------------------------------------------

class TestHealthEndpoints:
    def test_root(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert "service" in data

    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"

    def test_version(self, client):
        resp = client.get("/version")
        assert resp.status_code == 200
        assert "version" in resp.json()

    def test_ready_when_models_unavailable(self, client):
        with patch.object(config, "is_ready", return_value=False):
            resp = client.get("/ready")
            assert resp.status_code == 503

    def test_ready_when_models_available(self, client):
        with patch.object(config, "is_ready", return_value=True):
            resp = client.get("/ready")
            assert resp.status_code == 200
            assert resp.json()["status"] == "ready"


# ------------------------------------------------------------------
# Detection endpoints (mock models)
# ------------------------------------------------------------------

class TestDetectObjects:
    def test_detect_objects_returns_mock(self, client):
        jpeg = _make_dummy_jpeg()
        resp = client.post("/detect/objects", files={"file": ("test.jpg", jpeg, "image/jpeg")})
        assert resp.status_code == 200
        data = resp.json()
        assert "detections" in data
        assert isinstance(data["detections"], list)


class TestDetectPPE:
    def test_detect_ppe_no_model(self, client):
        jpeg = _make_dummy_jpeg()
        resp = client.post("/detect/ppe", files={"file": ("test.jpg", jpeg, "image/jpeg")})
        assert resp.status_code == 200
        data = resp.json()
        assert "detections" in data
        assert "compliance_status" in data

    def test_detect_ppe_with_camera_id(self, client):
        jpeg = _make_dummy_jpeg()
        resp = client.post(
            "/detect/ppe",
            files={"file": ("test.jpg", jpeg, "image/jpeg")},
            data={"camera_id": "cam-1", "confidence_threshold": "0.5"},
        )
        assert resp.status_code == 200


class TestDetectSmoke:
    def test_detect_smoke_no_model(self, client):
        jpeg = _make_dummy_jpeg()
        resp = client.post("/detect/smoke", files={"file": ("test.jpg", jpeg, "image/jpeg")})
        assert resp.status_code == 200
        data = resp.json()
        assert "hazards" in data
        assert isinstance(data["hazards"], list)


# ------------------------------------------------------------------
# API key middleware
# ------------------------------------------------------------------

class TestAPIKeyMiddleware:
    def test_unprotected_endpoint_without_key(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_protected_endpoint_rejected_when_key_set(self, client):
        config.AI_SERVICE_API_KEY = "test-secret-key"
        jpeg = _make_dummy_jpeg()
        resp = client.post("/detect/ppe", files={"file": ("test.jpg", jpeg, "image/jpeg")})
        assert resp.status_code == 401

    def test_protected_endpoint_accepted_with_correct_key(self, client):
        config.AI_SERVICE_API_KEY = "test-secret-key"
        jpeg = _make_dummy_jpeg()
        resp = client.post(
            "/detect/ppe",
            files={"file": ("test.jpg", jpeg, "image/jpeg")},
            headers={"X-AI-Service-Key": "test-secret-key"},
        )
        assert resp.status_code == 200

    def test_protected_endpoint_rejected_with_wrong_key(self, client):
        config.AI_SERVICE_API_KEY = "test-secret-key"
        jpeg = _make_dummy_jpeg()
        resp = client.post(
            "/detect/ppe",
            files={"file": ("test.jpg", jpeg, "image/jpeg")},
            headers={"X-AI-Service-Key": "wrong-key"},
        )
        assert resp.status_code == 401
