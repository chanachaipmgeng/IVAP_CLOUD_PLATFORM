"""
PyTorch CUDA arch vs GPU: Ultralytics YOLO uses Torch; wheels ship a fixed set of SMs.
If the host GPU (e.g. Blackwell sm_120) is not in that set, ``.to("cuda:0")`` may warn and
inference can fail — route YOLO to CPU while InsightFace may still use ONNX Runtime CUDA.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Per-process memo so repeated calls (e.g. warm_models + acquire_yolo) do not re-log warnings.
_yolo_effective_device_cache: dict[str, str] = {}


def _gpu_sm_tag() -> str | None:
    import torch

    if not torch.cuda.is_available():
        return None
    major, minor = torch.cuda.get_device_capability(0)
    return f"sm_{10 * major + minor}"


def torch_wheel_supports_current_gpu() -> bool:
    """True if this PyTorch build lists an arch tag matching the current CUDA device."""
    import torch

    if not torch.cuda.is_available():
        return False
    get_arch_list = getattr(torch.cuda, "get_arch_list", None)
    if get_arch_list is None:
        return True
    try:
        supported = set(get_arch_list())
    except Exception:
        return True
    if not supported:
        return True
    tag = _gpu_sm_tag()
    if tag is None:
        return False
    return tag in supported


def effective_yolo_device(requested: str) -> str:
    """
    Map ``WORKER_DEVICE`` to a device safe for Ultralytics (PyTorch).
    Falls back to CPU when CUDA is requested but this Torch binary lacks the GPU's SM.
    """
    r = (requested or "cpu").strip() or "cpu"
    if not r.startswith("cuda"):
        return r
    cached = _yolo_effective_device_cache.get(r)
    if cached is not None:
        return cached
    try:
        import torch

        if not torch.cuda.is_available():
            logger.warning(
                "YOLO: CUDA requested (%s) but torch.cuda.is_available() is False; using cpu",
                r,
            )
            _yolo_effective_device_cache[r] = "cpu"
            return "cpu"
        if not torch_wheel_supports_current_gpu():
            tag = _gpu_sm_tag()
            name = torch.cuda.get_device_name(0)
            cap = torch.cuda.get_device_capability(0)
            try:
                arch_list = getattr(torch.cuda, "get_arch_list", lambda: [])()
            except Exception:
                arch_list = []
            logger.warning(
                "YOLO: PyTorch build does not include GPU arch %s for %s %s; "
                "using cpu for Ultralytics. Arch list: %s. "
                "Upgrade PyTorch (see https://pytorch.org/get-started/locally/) or set WORKER_DEVICE=cpu. "
                "InsightFace may still run on CUDA via ONNX Runtime.",
                tag,
                name,
                cap,
                sorted(arch_list)[:20],
            )
            _yolo_effective_device_cache[r] = "cpu"
            return "cpu"
    except Exception:
        logger.exception("YOLO: device probe failed; keeping requested device %s", r)
        _yolo_effective_device_cache[r] = r
        return r
    _yolo_effective_device_cache[r] = r
    return r
