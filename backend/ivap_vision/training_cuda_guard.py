"""CUDA VRAM checks before AI Studio YOLO training (shared GPU with inference worker)."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# MiB — refuse to start when free VRAM is below this (validation often needs a spike).
_DEFAULT_MIN_FREE_MIB = 2048


class TrainingCudaUnavailableError(RuntimeError):
    """Raised when GPU memory is too low to start or safely continue training."""


def is_cuda_device(device: str | int) -> bool:
    if isinstance(device, int) and not isinstance(device, bool):
        return device >= 0
    s = str(device).strip().lower()
    return s == "cuda" or s.startswith("cuda:")


def _cuda_index(device: str | int) -> int:
    if isinstance(device, int) and not isinstance(device, bool):
        return max(0, device)
    s = str(device).strip().lower()
    if s == "cuda":
        return 0
    if s.startswith("cuda:"):
        try:
            return int(s.split(":", 1)[1])
        except ValueError:
            return 0
    return 0


def cuda_training_failure_hint() -> str:
    return (
        "GPU training failed (CUDA error during train/validate). "
        "If the message mentions 'no kernel image', your GPU (e.g. RTX 50 / sm_120) "
        "needs a PyTorch cu128 worker image: `docker compose build training-worker worker` "
        "then `docker compose up -d training-worker worker`. "
        "Otherwise VRAM may be exhausted — stop inference worker: "
        "`docker compose stop worker` then retry. "
        "Or lower batch_size/imgsz, set device=cpu, or use "
        "docker compose -f docker-compose.yml -f docker-compose.worker-cpu.yml for CPU training."
    )


def is_cuda_training_failure(exc: BaseException) -> bool:
    name = type(exc).__name__
    if name in ("AcceleratorError", "OutOfMemoryError", "CudaOutOfMemoryError"):
        return True
    msg = str(exc).lower()
    return "cuda" in msg and (
        "out of memory" in msg
        or "unknown error" in msg
        or "no kernel image" in msg
        or "accelerator" in name.lower()
    )


def prepare_cuda_for_training(device: str | int) -> dict[str, Any]:
    """``empty_cache`` + optional hard stop when free VRAM is critically low."""
    if not is_cuda_device(device):
        return {"cuda": False}

    min_free_mib = int(
        os.environ.get("TRAINING_CUDA_MIN_FREE_MIB", str(_DEFAULT_MIN_FREE_MIB))
    )
    idx = _cuda_index(device)

    try:
        import torch
    except ModuleNotFoundError:
        return {"cuda": True, "torch": False}

    if not torch.cuda.is_available():
        raise TrainingCudaUnavailableError(
            "WORKER_DEVICE requests CUDA but torch.cuda.is_available() is False inside training-worker."
        )

    torch.cuda.empty_cache()
    free_b, total_b = torch.cuda.mem_get_info(idx)
    free_mib = free_b // (1024 * 1024)
    total_mib = total_b // (1024 * 1024)
    used_mib = total_mib - free_mib
    info = {
        "cuda": True,
        "device_index": idx,
        "free_mib": free_mib,
        "total_mib": total_mib,
        "used_mib": used_mib,
    }
    logger.info(
        "CUDA before training: device=%s free=%d MiB / total=%d MiB (min_free=%d MiB)",
        device,
        free_mib,
        total_mib,
        min_free_mib,
    )
    if free_mib < min_free_mib:
        raise TrainingCudaUnavailableError(
            f"Only {free_mib} MiB GPU memory free (need >= {min_free_mib} MiB). "
            f"The inference worker often holds YOLO/InsightFace on the same GPU — "
            f"run `docker compose stop worker` and retry training, or reduce batch_size/imgsz. "
            f"({used_mib}/{total_mib} MiB already in use on cuda:{idx})"
        )
    if free_mib < min_free_mib + 1024:
        logger.warning(
            "Low GPU headroom (%d MiB free). Validation may fail with cudaErrorUnknown; "
            "consider stopping the inference worker first.",
            free_mib,
        )
    return info
