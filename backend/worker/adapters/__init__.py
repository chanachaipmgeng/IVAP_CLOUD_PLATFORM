"""Phase 3.1 — Pluggable inference adapter registry.

This module exposes :class:`BaseInferenceAdapter` (the abstract contract every
model runtime must implement) plus the ``register_adapter`` decorator and
``get_adapter_for_model_type`` lookup. The registry is the **single source of
truth** for the worker's supported model architectures — adding a new model
type (segmentation, pose, OCR, anomaly detection, BYO ONNX …) becomes a single
file change instead of editing three different ``if model_type in (...)``
chains across the worker and the API.

Adapters are imported on first use via :func:`ensure_adapters_loaded`. They are
side-effect-only imports — importing them runs ``@register_adapter(...)`` which
populates ``ADAPTERS``.
"""

from __future__ import annotations

from .base import (
    ADAPTERS,
    BaseInferenceAdapter,
    AdapterDescriptor,
    ensure_adapters_loaded,
    get_adapter_class,
    get_adapter_descriptors,
    register_adapter,
    supported_model_types,
)

__all__ = [
    "ADAPTERS",
    "AdapterDescriptor",
    "BaseInferenceAdapter",
    "ensure_adapters_loaded",
    "get_adapter_class",
    "get_adapter_descriptors",
    "register_adapter",
    "supported_model_types",
]
