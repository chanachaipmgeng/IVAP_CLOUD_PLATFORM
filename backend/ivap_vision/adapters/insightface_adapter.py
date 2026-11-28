"""Phase 3.1 — InsightFace adapter (face detection + 512-d embedding).

Reuses the existing shared FaceRecognizer cache so multiple pipelines that
target the same ``buffalo_l`` bundle share GPU memory. The bundle name is
resolved via :func:`worker.model_path_utils.insightface_bundle_name` —
``insightface_bundle_name(None)`` returns ``"buffalo_l"`` for the default
catalog.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from ivap_vision.model_cache import acquire_face
from ivap_vision.model_path_utils import insightface_bundle_name

from .base import AdapterDescriptor, BaseInferenceAdapter, register_adapter

logger = logging.getLogger(__name__)


@register_adapter(
    "insightface",
    "face_recognition",
    "face",
    descriptors=(
        AdapterDescriptor(
            code="insightface",
            label="InsightFace — Face recognition",
            file_extensions=(".onnx", ".pt"),
            default_config={"det_size": [640, 640]},
            description="InsightFace face detector + 512-d ArcFace embedding (buffalo_l bundle).",
        ),
    ),
)
class InsightFaceAdapter(BaseInferenceAdapter):
    """InsightFace bundle adapter."""

    def load(self) -> None:
        if self._model is not None:
            return
        bundle = insightface_bundle_name(self._model_path)
        det_size = tuple(self._config.get("det_size", (640, 640)))
        rec, rel = acquire_face(self._device, bundle, det_size)
        self._model = rec
        self._release = rel

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self._model is None:
            self.load()
        return self._model.predict(frame)

    def predict_batch(self, frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
        if not frames:
            return []
        if self._model is None:
            self.load()
        if hasattr(self._model, "predict_batch"):
            return self._model.predict_batch(frames)
        return [self._model.predict(f) for f in frames]
