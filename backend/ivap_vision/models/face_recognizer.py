import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# Enrollment quality. Live ``predict`` does not apply these gates.
MIN_DET_SCORE = 0.5
MIN_FACE_SIZE = 80
# Stream match default in ``face_matcher`` / pipeline ``face_threshold``.
FACE_MATCH_THRESHOLD = 0.6


def passes_enrollment_quality(bbox: Any, score: float) -> bool:
    """True when a detected face is large and confident enough to enroll."""
    try:
        x1, y1, x2, y2 = (float(v) for v in bbox)
        det = float(score)
    except (TypeError, ValueError):
        return False
    if det < MIN_DET_SCORE:
        return False
    return (x2 - x1) >= MIN_FACE_SIZE and (y2 - y1) >= MIN_FACE_SIZE


def _enrollment_embedding(bbox: Any, score: float, embedding: Any) -> np.ndarray | None:
    if embedding is None:
        return None
    if passes_enrollment_quality(bbox, score):
        return np.asarray(embedding, dtype=np.float32)
    try:
        det = float(score)
        x1, y1, x2, y2 = (float(v) for v in bbox)
        face_w, face_h = x2 - x1, y2 - y1
    except (TypeError, ValueError):
        logger.warning("Face enrollment quality check failed")
        return None
    if det < MIN_DET_SCORE:
        logger.warning("Face detection score too low: %.3f", det)
    else:
        logger.warning(
            "Face too small: %dx%d (min %d)",
            int(face_w),
            int(face_h),
            MIN_FACE_SIZE,
        )
    return None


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
        # Prime CUDA/cuDNN kernels here so the first live frame does not stall
        # the browser/RTSP stream loop (InsightFace defaults to exhaustive cuDNN
        # algo search on first get()).
        try:
            w, h = int(self._det_size[0]), int(self._det_size[1])
            self._app.get(np.zeros((h, w, 3), dtype=np.uint8))
            logger.info("InsightFace dummy infer complete (det_size=%sx%s)", w, h)
        except Exception:
            logger.exception(
                "InsightFace dummy infer after load failed — continuing with loaded model"
            )
        logger.info("InsightFace model loaded successfully")

    def _encode_jpeg(self, frame: np.ndarray) -> bytes | None:
        import cv2

        ok, buf = cv2.imencode(".jpg", frame)
        if not ok:
            return None
        return buf.tobytes()

    def _try_core(self, frame: np.ndarray, *, max_faces: int = 16) -> list[dict[str, Any]] | None:
        try:
            from ivap_vision.ai_core_face import (
                ai_core_face_enabled,
                face_embed,
                map_embed_faces,
            )
        except Exception:  # noqa: BLE001
            return None
        if not ai_core_face_enabled():
            return None
        encoded = self._encode_jpeg(frame)
        if encoded is None:
            return None
        payload = face_embed(encoded, max_faces=max_faces)
        if payload is None:
            return None
        return map_embed_faces(payload)

    def _local_face_allowed(self) -> bool:
        try:
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback
            from ivap_vision.ai_core_face import ai_core_face_enabled

            if ai_core_face_enabled() and not ai_core_direct_fallback():
                return False
        except Exception:  # noqa: BLE001
            pass
        return True

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        remote = self._try_core(frame)
        if remote is not None:
            return remote
        if not self._local_face_allowed():
            return []
        if self._app is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        triton = self._predict_frames_triton([frame])
        if triton is not None:
            return triton[0]
        faces = self._app.get(frame)
        return self._faces_to_detections(faces)

    def predict_batch(self, frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
        """Batch inference for use with ``worker.inference_batcher``.

        เมื่อ ``INFERENCE_BACKEND=triton`` ขั้น recognition (ArcFace) จะถูกส่งเป็น
        batch เดียวข้ามทุกเฟรมไปยัง Triton (dynamic batching ข้าม worker) — ดู
        :meth:`_predict_frames_triton`.

        Path local: InsightFace's ``FaceAnalysis.get()`` ใช้ ONNX Runtime ที่ภายใน
        จะรัน sub-models (RetinaFace detector + ArcFace recognizer) ทีละภาพ จึงไม่มี
        true-batch API ใน upstream. การวนเรียก ``self._app.get`` ยังคงเร็วกว่าการ
        fallback ผ่าน asyncio.to_thread รายเฟรมใน batcher เพราะ:
          * ไม่ต้องสลับ thread/coroutine ระหว่างเฟรม
          * แชร์ GIL/CUDA context ภายใน call เดียว
          * ลด overhead ของ event loop scheduling เมื่อมีหลาย pipeline ใบหน้า
        """
        if not frames:
            return []
        if self._try_core(frames[0]) is not None or not self._local_face_allowed():
            return [self.predict(f) for f in frames]
        if self._app is None:
            raise RuntimeError("Model not loaded. Call load() first.")
        triton = self._predict_frames_triton(frames)
        if triton is not None:
            return triton
        return [self._faces_to_detections(self._app.get(f)) for f in frames]

    # ── Triton path (INFERENCE_BACKEND=triton) ─────────────────────────────
    # Detection (SCRFD) ทำ local เพราะ post-processing (anchor decode + NMS)
    # ผูกกับโค้ด insightface; ขั้น recognition ซึ่งเป็นส่วนที่หนักเมื่อมีหลายหน้า
    # ส่ง aligned crops ทั้ง batch ไป Triton แล้วให้ server รวม batch ข้าม worker.

    def _predict_frames_triton(
        self, frames: list[np.ndarray]
    ) -> list[list[dict[str, Any]]] | None:
        """คืน detections ครบทุกเฟรม หรือ ``None`` เพื่อให้ caller ใช้ path local เดิม."""
        from ivap_vision import triton_client

        if not triton_client.is_triton_enabled():
            return None
        try:
            results: list[list[dict[str, Any]]] = []
            crops: list[np.ndarray] = []
            slots: list[dict[str, Any]] = []  # รับ embedding ตามลำดับเดียวกับ crops
            for frame in frames:
                bboxes, kpss = self._detect_faces(frame)
                dets: list[dict[str, Any]] = []
                for i in range(bboxes.shape[0]):
                    det: dict[str, Any] = {
                        "bbox": bboxes[i, 0:4].tolist(),
                        "confidence": float(bboxes[i, 4]),
                        "label": "face",
                    }
                    dets.append(det)
                    if kpss is not None:
                        crops.append(self._align_face(frame, kpss[i]))
                        slots.append(det)
                results.append(dets)

            if crops:
                embeddings = triton_client.predict_face_embeddings_sync(crops)
                backend = "triton"
                if embeddings is None:
                    rec = getattr(self._app, "models", {}).get("recognition")
                    if rec is None:
                        return None
                    embeddings = rec.get_feat(crops)
                    backend = "local_fallback"
                self._record_embed_metric(backend, len(crops))
                for det, emb in zip(slots, embeddings, strict=True):
                    det["embedding"] = np.asarray(emb).tolist()
            return results
        except Exception:
            logger.exception("Triton face path failed — fallback to FaceAnalysis.get")
            return None

    def _detect_faces(self, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        """SCRFD detect — คืน (bboxes (N,5), kpss (N,5,2) | None) เหมือน FaceAnalysis.get."""
        return self._app.det_model.detect(frame, max_num=0, metric="default")

    @staticmethod
    def _align_face(frame: np.ndarray, kps: np.ndarray) -> np.ndarray:
        from insightface.utils import face_align

        return face_align.norm_crop(frame, landmark=kps, image_size=112)

    @staticmethod
    def _record_embed_metric(backend: str, n: int) -> None:
        try:
            from worker import metrics as worker_metrics

            worker_metrics.triton_face_embed_frames.labels(backend=backend).inc(n)
        except Exception:  # pragma: no cover - metrics เป็น best-effort
            pass

    @staticmethod
    def _faces_to_detections(faces: Any) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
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
        remote = self._try_core(frame, max_faces=1)
        if remote is not None:
            candidates = [d for d in remote if "embedding" in d]
            if not candidates:
                return None
            best_det = max(candidates, key=lambda d: d["confidence"])
            return _enrollment_embedding(
                best_det["bbox"], best_det["confidence"], best_det["embedding"]
            )
        if not self._local_face_allowed():
            return None
        if self._app is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        triton = self._predict_frames_triton([frame])
        if triton is not None:
            candidates = [d for d in triton[0] if "embedding" in d]
            if len(candidates) > 1:
                logger.warning(
                    "Multiple faces detected (%d), using highest confidence",
                    len(candidates),
                )
            if not candidates:
                return None
            best_det = max(candidates, key=lambda d: d["confidence"])
            return _enrollment_embedding(
                best_det["bbox"], best_det["confidence"], best_det["embedding"]
            )

        faces = self._app.get(frame)
        if not faces:
            return None
        if len(faces) > 1:
            logger.warning(
                "Multiple faces detected (%d), using highest confidence",
                len(faces),
            )

        best = max(faces, key=lambda f: f.det_score)
        return _enrollment_embedding(best.bbox, best.det_score, best.embedding)

    def compare_faces(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray,
        threshold: float = FACE_MATCH_THRESHOLD,
    ) -> tuple[bool, float]:
        from numpy.linalg import norm

        similarity = float(
            np.dot(embedding1, embedding2) / (norm(embedding1) * norm(embedding2))
        )
        return similarity >= threshold, similarity

    def unload(self) -> None:
        self._app = None
        logger.info("InsightFace model unloaded")
