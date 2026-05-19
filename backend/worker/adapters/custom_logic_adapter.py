"""Phase 3.1 — ``custom_logic`` adapter (zero-model algorithms).

Roughly thirty algorithms in the seeded catalog (``seed_algorithms.py``) don't
own a weight file at all — they are post-processing rules layered on top of an
upstream YOLO step's detections (loitering, line-crossing, dwell-time, crowd-
count-in-zone, …). Phase 3.3 will plug each algorithm into its own ``custom_logic``
implementation module; for Phase 3.1 we simply give the registry an adapter
that returns ``[]`` and never tries to load a weight — exactly matching the
existing ``model_type == "custom_logic"`` branch in ``_load_single_model``.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .base import AdapterDescriptor, BaseInferenceAdapter, register_adapter


@register_adapter(
    "custom_logic",
    descriptors=(
        AdapterDescriptor(
            code="custom_logic",
            label="Custom logic",
            file_extensions=(),
            default_config={},
            description="Post-processing only — operates on the previous cascade step's detections.",
            supports_batching=False,
        ),
    ),
)
class CustomLogicAdapter(BaseInferenceAdapter):
    """No-op model; Phase 3.3 will plug a per-algorithm rule registry in here."""

    def load(self) -> None:  # noqa: D401 - no model to load
        self._model = self  # truthy sentinel so cascading dispatch doesn't skip the step

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:  # noqa: ARG002
        return []

    def predict_batch(self, frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
        return [[] for _ in frames]
