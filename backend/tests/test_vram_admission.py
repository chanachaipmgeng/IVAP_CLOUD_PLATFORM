"""Tests for VRAM-aware pipeline start admission."""

from __future__ import annotations

import json
import time

import pytest

from app.core.exceptions import BadRequestException
from app.services.vram_admission import assert_vram_allows_start
from tests.conftest import _FakeRedis


@pytest.mark.asyncio
async def test_vram_admission_disabled_is_noop(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VRAM_ADMISSION_MIN_MB", 0, raising=False)
    redis = _FakeRedis()
    await assert_vram_allows_start(redis)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_vram_admission_fail_open_without_cuda_heartbeats(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VRAM_ADMISSION_MIN_MB", 512, raising=False)
    redis = _FakeRedis()
    await redis.set(
        "ai_vision:worker_heartbeat:cpu-1",
        json.dumps({"timestamp": time.time(), "rss_mb": 100}),
    )
    await assert_vram_allows_start(redis)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_vram_admission_rejects_when_all_gpus_low(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VRAM_ADMISSION_MIN_MB", 1024, raising=False)
    redis = _FakeRedis()
    now = time.time()
    await redis.set(
        "ai_vision:worker_heartbeat:gpu-a",
        json.dumps({"timestamp": now, "cuda_free_mb": 200, "cuda_total_mb": 8192}),
    )
    await redis.set(
        "ai_vision:worker_heartbeat:gpu-b",
        json.dumps({"timestamp": now, "cuda_free_mb": 400, "cuda_total_mb": 8192}),
    )
    with pytest.raises(BadRequestException) as ei:
        await assert_vram_allows_start(redis)  # type: ignore[arg-type]
    assert "Insufficient GPU memory" in ei.value.detail


@pytest.mark.asyncio
async def test_vram_admission_allows_when_any_gpu_has_headroom(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VRAM_ADMISSION_MIN_MB", 1024, raising=False)
    redis = _FakeRedis()
    now = time.time()
    await redis.set(
        "ai_vision:worker_heartbeat:gpu-low",
        json.dumps({"timestamp": now, "cuda_free_mb": 200}),
    )
    await redis.set(
        "ai_vision:worker_heartbeat:gpu-ok",
        json.dumps({"timestamp": now, "cuda_free_mb": 2048}),
    )
    await assert_vram_allows_start(redis)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_vram_admission_ignores_stale_heartbeats(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VRAM_ADMISSION_MIN_MB", 512, raising=False)
    redis = _FakeRedis()
    await redis.set(
        "ai_vision:worker_heartbeat:stale",
        json.dumps({"timestamp": time.time() - 120, "cuda_free_mb": 50}),
    )
    # No fresh cuda heartbeats → fail open
    await assert_vram_allows_start(redis)  # type: ignore[arg-type]
