import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class FaceRecognizer:
    def __init__(
        self,
        model_path: str | None = None,
        det_size: tuple[int, int] = (640, 640),
        device: str = "cuda:0",
    ):
        self._model_path = model_path
        self._det_size = det_size
        self._device = device
        self._app = None

    def load(self) -> None:
        import insightface
        from insightface.app import FaceAnalysis

        logger.info("Loading InsightFace model on %s", self._device)

        use_cuda = self._device.lower().startswith("cuda")
        providers = (
            ["CUDAExecutionProvider", "CPUExecutionProvider"]
            if use_cuda
            else ["CPUExecutionProvider"]
        )
        gpu_id = 0
        if use_cuda and ":" in self._device:
            gpu_id = int(self._device.split(":")[1])
        ctx_id = gpu_id if use_cuda else -1

        self._app = FaceAnalysis(
            name=self._model_path or "buffalo_l",
            providers=providers,
            allowed_modules=["detection", "recognition"],
        )
        self._app.prepare(ctx_id=ctx_id, det_size=self._det_size)
        logger.info("InsightFace model loaded successfully")

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self._app is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        faces = self._app.get(frame)
        detections = []

        for face in faces:
            bbox = face.bbox.tolist()
            det_score = float(face.det_score)

            detection: dict[str, Any] = {
                "bbox": bbox,
                "confidence": det_score,
                "label": "face",
            }

            if face.embedding is not None:
                detection["embedding"] = face.embedding.tolist()

            detections.append(detection)

        return detections

    def get_embedding(self, frame: np.ndarray) -> np.ndarray | None:
        if self._app is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        faces = self._app.get(frame)
        if not faces:
            return None

        best = max(faces, key=lambda f: f.det_score)
        return best.embedding

    def compare_faces(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray,
        threshold: float = 0.4,
    ) -> tuple[bool, float]:
        from numpy.linalg import norm

        similarity = float(
            np.dot(embedding1, embedding2) / (norm(embedding1) * norm(embedding2))
        )
        return similarity >= threshold, similarity

    def unload(self) -> None:
        self._app = None
        logger.info("InsightFace model unloaded")
