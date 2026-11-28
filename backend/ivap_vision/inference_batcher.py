import asyncio
import logging
import os
import time
from typing import Any

import numpy as np

from ivap_vision import triton_client
from ivap_vision.models.face_recognizer import FaceRecognizer
from ivap_vision.models.yolo_detector import YOLODetector
from worker import metrics as worker_metrics

logger = logging.getLogger(__name__)

# Tunable without a code change. MAX_WAIT_SECONDS is the *accumulation window*:
# how long the loop lets near-simultaneous frames pile up before dispatching, to
# keep GPU batches full. Lower = lower latency, slightly smaller batches.
MAX_BATCH_SIZE = int(os.getenv("INFERENCE_MAX_BATCH_SIZE", "8"))
MAX_WAIT_SECONDS = float(os.getenv("INFERENCE_BATCH_WAIT_SECONDS", "0.02"))
# Granularity of the accumulation wait while frames are actively arriving.
_ACCUMULATE_STEP = 0.005


class InferenceBatcher:
    def __init__(self):
        self._queues = {}  # model_code -> list of (frame, future, model, config, task, frame_count)
        self._locks = {}
        self._task = None
        self._running = False
        # Event-driven wakeup: set on every enqueue so the loop never has to
        # poll on a fixed interval when the worker is idle.
        self._wakeup = asyncio.Event()
        # Strong refs to in-flight _process_batch tasks; the loop only holds weak
        # refs, so an un-anchored task could be GC'd mid-inference (RUF006).
        self._inflight: set[asyncio.Task[None]] = set()

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._batching_loop())

    def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
        self._wakeup.set()  # unblock the loop so it can observe _running=False

    async def enqueue_frame(
        self,
        model_code: str,
        frame: np.ndarray,
        model: Any,
        config: dict,
        task: dict,
        frame_count: int,
    ) -> list[dict[str, Any]]:
        if not self._running:
            self.start()

        loop = asyncio.get_running_loop()
        future = loop.create_future()

        if model_code not in self._queues:
            self._queues[model_code] = []
            self._locks[model_code] = asyncio.Lock()

        async with self._locks[model_code]:
            self._queues[model_code].append(
                (frame, future, model, config, task, frame_count)
            )

        self._wakeup.set()
        return await future

    def _any_batch_full(self) -> bool:
        return any(len(q) >= MAX_BATCH_SIZE for q in self._queues.values())

    async def _batching_loop(self):
        while self._running:
            try:
                # Block (no busy polling) until a frame is enqueued. The timeout
                # just lets the loop notice _running going False for shutdown.
                try:
                    await asyncio.wait_for(self._wakeup.wait(), timeout=1.0)
                except TimeoutError:
                    continue
                self._wakeup.clear()
                if not self._running:
                    break

                # Brief accumulation so frames from multiple pipelines that land
                # close together still share a GPU batch — but bail out early the
                # moment any queue can already fill a full batch (caps latency).
                waited = 0.0
                while (
                    waited < MAX_WAIT_SECONDS
                    and self._running
                    and not self._any_batch_full()
                ):
                    await asyncio.sleep(_ACCUMULATE_STEP)
                    waited += _ACCUMULATE_STEP

                any_remaining = False
                for model_code in list(self._queues.keys()):
                    async with self._locks[model_code]:
                        queue = self._queues[model_code]
                        if not queue:
                            continue
                        batch = queue[:MAX_BATCH_SIZE]
                        del self._queues[model_code][:MAX_BATCH_SIZE]
                        if self._queues[model_code]:
                            any_remaining = True
                    if batch:
                        t = asyncio.create_task(self._process_batch(model_code, batch))
                        self._inflight.add(t)
                        t.add_done_callback(self._inflight.discard)

                # Leftovers beyond one batch — re-arm immediately, don't wait for
                # the next enqueue.
                if any_remaining:
                    self._wakeup.set()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Error in batching loop")
                await asyncio.sleep(1)

    async def _process_batch(self, model_code: str, batch: list):
        try:
            model = batch[0][2]
            frames = [item[0] for item in batch]
            config = batch[0][3]

            # Determine model_type label for Prometheus. The shared face model is
            # a ThreadSafeFaceWrapper (not a FaceRecognizer), so detect it by its
            # face-only `get_embedding` method.
            if isinstance(model, YOLODetector):
                m_type = "yolo"
            elif isinstance(model, FaceRecognizer) or hasattr(model, "get_embedding"):
                m_type = "insightface"
            else:
                m_type = (
                    type(model).__name__.lower() if model is not None else "unknown"
                )
            # YOLO ผ่าน Triton ได้เฉพาะ detector ที่ใช้ weight เดียวกับที่ export
            # เป็นโมเดล ``yolov8`` บน Triton (custom/platform weights ต้อง local)
            use_triton_yolo = (
                m_type == "yolo"
                and triton_client.is_triton_enabled()
                and triton_client.yolo_eligible(
                    getattr(model, "model_path", None),
                    getattr(model, "tracking_enabled", False),
                )
            )
            # face path: FaceRecognizer ส่งขั้น recognition ให้ Triton ภายใน
            # predict_batch เอง (detection ยัง local) — นับเป็น backend triton
            # เมื่อ flag เปิด; การ fallback รายครั้งดูจาก counter
            # ai_vision_triton_face_embed_frames_total{backend} แทน
            backend = (
                "triton"
                if (
                    use_triton_yolo
                    or (m_type == "insightface" and triton_client.is_triton_enabled())
                )
                else "local"
            )

            worker_metrics.ai_inference_batch_size.labels(
                model_code=model_code
            ).observe(len(frames))

            t0 = time.monotonic()
            try:
                if isinstance(model, YOLODetector):
                    pred_conf = config.get("confidence")
                    if pred_conf is None:
                        pred_conf = config.get("confidence_threshold")
                    pred_iou = config.get("nms_threshold")

                    # Feature flag: ส่ง batch ให้ Triton เมื่อเปิด — มี dynamic batching
                    # ระดับ engine ที่แชร์ระหว่าง worker ทุกตัว (Phase 4 plan)
                    if use_triton_yolo:
                        triton_results = await triton_client.predict_yolo(
                            frames,
                            conf_threshold=float(pred_conf or 0.25),
                            iou_threshold=float(pred_iou or 0.45),
                            names=getattr(model, "names", None),
                        )
                        if any(triton_results):
                            batch_results = triton_results
                        else:
                            # Triton fallback (server down / model missing) — กลับไปใช้ local
                            backend = "local_fallback"
                            batch_results = await asyncio.to_thread(
                                model.predict_batch,
                                frames,
                                conf=pred_conf,
                                iou=pred_iou,
                            )
                    else:
                        batch_results = await asyncio.to_thread(
                            model.predict_batch, frames, conf=pred_conf, iou=pred_iou
                        )
                elif isinstance(model, FaceRecognizer) or hasattr(
                    model, "predict_batch"
                ):
                    # ส่งทั้ง batch เข้า predict_batch ใน thread เดียว — ลด overhead
                    # ของการ schedule async-to-thread รายเฟรม (เร็วขึ้น ~20–40%
                    # บนสตรีมใบหน้าหลาย pipeline พร้อมกัน)
                    batch_results = await asyncio.to_thread(model.predict_batch, frames)
                else:
                    batch_results = []
                    for frame in frames:
                        res = await asyncio.to_thread(model.predict, frame)
                        batch_results.append(res)
            finally:
                worker_metrics.ai_inference_duration.labels(
                    model_code=model_code, model_type=m_type, backend=backend
                ).observe(time.monotonic() - t0)

            for i, result in enumerate(batch_results):
                for d in result:
                    d["algorithm_code"] = model_code
                # Detection counters + confidence histogram
                worker_metrics.record_detections(model_code, result)
                if not batch[i][1].done():
                    batch[i][1].set_result(result)

        except Exception as e:
            logger.exception("Batch prediction error for %s", model_code)
            worker_metrics.ai_inference_errors.labels(
                model_code=model_code, error_type=type(e).__name__
            ).inc()
            for item in batch:
                if not item[1].done():
                    item[1].set_exception(e)


global_batcher = InferenceBatcher()
