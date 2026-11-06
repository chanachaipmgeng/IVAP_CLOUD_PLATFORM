"""Unit tests for previously uncovered pure helpers (image/metrics/response/api/tx)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

# NOTE: do not import ``app.utils.metrics`` here — its Counter names collide with
# prometheus-fastapi-instrumentator on the default registry once ``app.main`` loads.
from app.utils import api_versioning, image_helpers, response_helpers, transaction


def test_image_helpers_roundtrip_and_bbox():
    frame = np.zeros((32, 48, 3), dtype=np.uint8)
    frame[4:20, 6:30] = 200
    b64 = image_helpers.encode_frame_to_base64(frame)
    decoded = image_helpers.decode_base64_to_frame(b64)
    assert decoded.shape[0] == 32 and decoded.shape[1] == 48

    jpeg = image_helpers.frame_to_bytes(frame, fmt="JPEG", quality=70)
    assert jpeg[:2] == b"\xff\xd8"
    png = image_helpers.frame_to_bytes(frame, fmt="PNG")
    assert png[:8] == b"\x89PNG\r\n\x1a\n"

    drawn = image_helpers.draw_bounding_boxes(
        frame,
        [
            {"bbox": [2, 2, 20, 18], "label": "person", "confidence": 0.91},
            {"bbox": [1, 1], "label": "skip"},
            {"bbox": [0, 0, 10, 10], "confidence": 0.5},
        ],
    )
    assert drawn.shape == frame.shape
    assert not np.array_equal(drawn, frame)


def test_response_helpers_envelopes():
    ok = response_helpers.success_response({"a": 1}, message="ok", status_code=201)
    assert ok.status_code == 201
    assert ok.body  # JSONResponse body

    err = response_helpers.error_response(
        "boom",
        status_code=422,
        code="VALIDATION",
        details={"field": "x"},
        request_id="rid-1",
    )
    assert err.status_code == 422

    page = response_helpers.paginated_response(items=[1, 2], total=5, page=1, size=2)
    assert page.status_code == 200
    zero = response_helpers.paginated_response(items=[], total=0, page=1, size=0)
    assert zero.status_code == 200


def test_api_versioning_helpers():
    assert api_versioning.get_version_from_path("/api/v1/events") == "v1"
    assert api_versioning.get_version_from_path("/health") is None
    assert api_versioning.is_deprecated("v1") is False
    headers = api_versioning.get_deprecation_headers("v1")
    assert headers[api_versioning.VERSION_HEADER] == "v1"
    assert api_versioning.get_deprecation_headers("v9") == {}

    api_versioning.API_VERSIONS["v_test"] = {
        "status": api_versioning.VersionStatus.STABLE,
        "released_at": "2026-01-01",
        "deprecated_at": None,
        "sunset_date": None,
        "support_until": None,
    }
    api_versioning.deprecate_version("v_test", date="2026-02-01")
    assert api_versioning.is_deprecated("v_test") is True
    dep = api_versioning.get_deprecation_headers("v_test")
    assert dep[api_versioning.DEPRECATION_HEADER].startswith("true")
    api_versioning.API_VERSIONS["v_test"]["status"] = (
        api_versioning.VersionStatus.SUNSET
    )
    api_versioning.API_VERSIONS["v_test"]["sunset_date"] = "2026-12-31"
    sun = api_versioning.get_deprecation_headers("v_test")
    assert sun[api_versioning.SUNSET_HEADER] == "2026-12-31"
    api_versioning.deprecate_version("missing")  # no-op
    api_versioning.API_VERSIONS.pop("v_test", None)


@pytest.mark.asyncio
async def test_transaction_commit_and_rollback():
    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    async with transaction.transaction(db) as session:
        assert session is db
    db.commit.assert_awaited_once()

    db.commit.reset_mock()
    db.rollback.reset_mock()
    with pytest.raises(RuntimeError):
        async with transaction.transaction(db):
            raise RuntimeError("fail")
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_nested_transaction_savepoint():
    savepoint = MagicMock()
    savepoint.commit = AsyncMock()
    savepoint.rollback = AsyncMock()
    db = MagicMock()
    db.begin_nested = AsyncMock(return_value=savepoint)

    async with transaction.nested_transaction(db):
        pass
    savepoint.commit.assert_awaited_once()

    savepoint.commit.reset_mock()
    savepoint.rollback.reset_mock()
    with pytest.raises(ValueError):
        async with transaction.nested_transaction(db):
            raise ValueError("inner")
    savepoint.rollback.assert_awaited_once()
