"""AI core model-registry cutover for IVAP (mocked :8091)."""

from __future__ import annotations

import base64
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

# Required Settings fields before importing app.core.config consumers.
# Use a postgres-shaped URL so app.db.session import (via other suites) accepts
# pool kwargs; this module does not open a real DB connection.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from app.core.config import get_settings
from app.services import ai_core_registry


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    ai_core_registry.reset_ai_core_registry_client()
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    yield
    ai_core_registry.reset_ai_core_registry_client()
    get_settings.cache_clear()


def test_flag_off_by_default():
    assert ai_core_registry.ai_core_registry_enabled() is False


def test_flag_requires_both(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    assert ai_core_registry.ai_core_registry_enabled() is False

    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert ai_core_registry.ai_core_registry_enabled() is True


def test_model_key_prefixes_tenant():
    cid = uuid4()
    key = ai_core_registry.ai_core_model_key(cid, "PPE Core!")
    assert key == f"ivap_{cid}_PPE_Core_"
    assert ai_core_registry.sanitize_registry_label(key, field="model_key") == key


@pytest.mark.parametrize(
    "bad",
    [
        "../../OTHER_KEY/versions/v1",
        "v1/../v2",
        "a/b",
        "a\\b",
        "",
        "bad label!",
        "x" * 81,
    ],
)
def test_sanitize_registry_label_rejects_unsafe_versions(bad: str):
    assert ai_core_registry.sanitize_registry_label(bad, field="version") is None


def test_sanitize_registry_label_accepts_safe_version():
    assert ai_core_registry.sanitize_registry_label("v1.2.3-rc1", field="version") == (
        "v1.2.3-rc1"
    )


def test_confined_weight_path_requires_models_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models = tmp_path / "models_store"
    models.mkdir()
    inside = models / "ok.pt"
    inside.write_bytes(b"inside")
    outside = tmp_path / "secret.env"
    outside.write_bytes(b"SECRET=1")

    monkeypatch.setenv("MODELS_DIR", str(models))
    get_settings.cache_clear()

    assert ai_core_registry.confined_weight_path(str(inside)) == inside.resolve()
    assert ai_core_registry.confined_weight_path(str(outside)) is None
    assert (
        ai_core_registry.confined_weight_path(f"file://{outside.resolve()}") is None
    )
    assert (
        ai_core_registry.confined_weight_path(f"file://{inside.resolve()}")
        == inside.resolve()
    )


@pytest.mark.asyncio
async def test_register_model_multipart_when_file_present(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models = tmp_path / "models_store"
    models.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(models))
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()

    weight = models / "w.pt"
    weight.write_bytes(b"weight-bytes")

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "modelKey": "k",
        "version": "1.0.0",
        "isCurrent": True,
    }

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.register_model(
            model_key="ivap_x_w",
            version="1.0.0",
            file_path=str(weight),
            activate=True,
        )

    assert out is not None
    assert out["version"] == "1.0.0"
    mock_client.post.assert_awaited()
    args, kwargs = mock_client.post.await_args
    assert args[0] == "/v1/models/register"
    assert "files" in kwargs
    assert kwargs["data"]["modelKey"] == "ivap_x_w"
    assert kwargs["data"]["activate"] == "true"
    assert kwargs["files"]["file"][1] == b"weight-bytes"


@pytest.mark.asyncio
async def test_register_model_skips_bytes_outside_models_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models = tmp_path / "models_store"
    models.mkdir()
    outside = tmp_path / "leak.pt"
    outside.write_bytes(b"DO-NOT-UPLOAD")

    monkeypatch.setenv("MODELS_DIR", str(models))
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"modelKey": "k", "version": "v1"}

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.register_model(
            model_key="ivap_x_w",
            version="v1",
            file_path=str(outside),
            storage_uri=f"file://{outside.resolve()}",
        )

    assert out is not None
    args, kwargs = mock_client.post.await_args
    assert args[0] == "/v1/models/register"
    assert "files" not in kwargs
    body = kwargs["json"]
    assert "artifactBase64" not in body
    assert body["storageUri"].startswith("file://")
    assert body["modelKey"] == "ivap_x_w"


@pytest.mark.asyncio
async def test_register_model_returns_none_on_http_error(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(side_effect=RuntimeError("boom"))

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.register_model(
            model_key="k",
            version="v1",
            storage_uri="file:///tmp/x.pt",
        )
    assert out is None


@pytest.mark.asyncio
async def test_activate_model_version_rejects_traversal(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    mock_client = AsyncMock()
    mock_client.post = AsyncMock()

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.activate_model_version(
            "ivap_ok_model",
            "../../OTHER_KEY/versions/v1",
        )

    assert out is None
    mock_client.post.assert_not_awaited()


@pytest.mark.asyncio
async def test_activate_model_version_uses_sanitized_path(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"version": "v2", "isCurrent": True}

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.activate_model_version("ivap_ok_model", "v2")

    assert out is not None
    mock_client.post.assert_awaited_once_with(
        "/v1/models/ivap_ok_model/versions/v2/activate"
    )


@pytest.mark.asyncio
async def test_sync_activate_falls_back_to_register(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models = tmp_path / "models_store"
    models.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(models))
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    weight = models / "a.pt"
    weight.write_bytes(b"a")
    cid = uuid4()

    with patch.object(
        ai_core_registry,
        "activate_model_version",
        new=AsyncMock(return_value=None),
    ):
        with patch.object(
            ai_core_registry,
            "register_model",
            new=AsyncMock(return_value={"modelKey": "k", "version": "v2"}),
        ) as reg:
            out = await ai_core_registry.sync_activate(
                company_id=cid,
                name="act_model",
                version="v2",
                file_path=str(weight),
            )

    assert out is not None
    reg.assert_awaited()
    assert reg.await_args.kwargs["activate"] is True
    assert reg.await_args.kwargs["model_key"] == ai_core_registry.ai_core_model_key(
        cid, "act_model"
    )


@pytest.mark.asyncio
async def test_activate_version_dual_writes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """activate_version should call sync_activate when the flag is on."""
    models = tmp_path / "models_store"
    models.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(models))
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    from app.services import model_registry_service

    weight = models / "ppe.pt"
    weight.write_bytes(b"ppe-bytes")
    cid = uuid4()
    version_id = uuid4()

    fake_model = MagicMock()
    fake_model.id = uuid4()
    fake_model.name = "ppe_core"
    fake_model.model_type = "yolov8"
    fake_model.config = {}
    fake_model.version = "v1"
    fake_model.file_path = str(weight)

    fake_row = MagicMock()
    fake_row.id = version_id
    fake_row.ai_model_id = fake_model.id
    fake_row.version_label = "v2"
    fake_row.storage_uri = "file:///x"
    fake_row.file_path = str(weight)
    fake_row.file_sha256 = "b" * 64
    fake_row.file_size_bytes = 9
    fake_row.class_list = ["helmet"]
    fake_row.metrics = None
    fake_row.dataset_version_id = None
    fake_row.source = "registry"
    fake_row.is_current = False
    fake_row.created_by_user_id = None
    fake_row.created_at = None
    fake_row.ai_model = fake_model

    db = AsyncMock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()

    sync = AsyncMock(return_value={"modelKey": "k", "version": "v2"})

    with patch.object(
        model_registry_service,
        "_get_version_for_company",
        new=AsyncMock(return_value=fake_row),
    ):
        with patch("app.services.audit_service.record", new=AsyncMock()):
            with patch("app.services.ai_core_registry.sync_activate", sync):
                with patch(
                    "app.services.ai_core_registry.ai_core_registry_enabled",
                    return_value=True,
                ):
                    entry = await model_registry_service.activate_version(
                        db, cid, version_id
                    )

    assert entry.name == "ppe_core"
    assert fake_row.is_current is True
    sync.assert_awaited()
    assert sync.await_args.kwargs["name"] == "ppe_core"
    assert sync.await_args.kwargs["version"] == "v2"


@pytest.mark.asyncio
async def test_register_with_metrics_uses_base64_only_when_confined(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models = tmp_path / "models_store"
    models.mkdir()
    weight = models / "m.pt"
    weight.write_bytes(b"metric-weight")

    monkeypatch.setenv("MODELS_DIR", str(models))
    monkeypatch.setenv("AI_CORE_REGISTRY_URL", "http://127.0.0.1:8091")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    ai_core_registry.reset_ai_core_registry_client()

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"modelKey": "k", "version": "v1"}
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)

    with patch.object(
        ai_core_registry, "_client_or_raise", new=AsyncMock(return_value=mock_client)
    ):
        out = await ai_core_registry.register_model(
            model_key="ivap_x_m",
            version="v1",
            file_path=str(weight),
            metrics={"mAP": 0.9},
        )

    assert out is not None
    body = mock_client.post.await_args.kwargs["json"]
    assert body["artifactBase64"] == base64.b64encode(b"metric-weight").decode("ascii")
    assert body["metrics"] == {"mAP": 0.9}
