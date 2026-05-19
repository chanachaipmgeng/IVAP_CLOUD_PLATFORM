import asyncio
import time
import logging
from typing import Any
import numpy as np
from worker.models.face_recognizer import FaceRecognizer
from worker.models.yolo_detector import YOLODetector
from worker import triton_client

logger = logging.getLogger(__name__)

MAX_BATCH_SIZE = 8
MAX_WAIT_SECONDS = 0.05

class InferenceBatcher:
    def __init__(self):
        self._queues = {}  # model_code -> list of (frame, future, model, config, task, frame_count)
        self._locks = {}
        self._task = None
        self._running = False
        
    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._batching_loop())
            
    def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            
    async def enqueue_frame(self, model_code: str, frame: np.ndarray, model: Any, config: dict, task: dict, frame_count: int) -> list[dict[str, Any]]:
        if not self._running:
            self.start()
            
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        
        if model_code not in self._queues:
            self._queues[model_code] = []
            self._locks[model_code] = asyncio.Lock()
            
        async with self._locks[model_code]:
            self._queues[model_code].append((frame, future, model, config, task, frame_count))
            
        return await future
        
    async def _batching_loop(self):
        while self._running:
            try:
                for model_code in list(self._queues.keys()):
                    async with self._locks[model_code]:
                        queue = self._queues[model_code]
                        if not queue:
                            continue
                        
                        batch = queue[:MAX_BATCH_SIZE]
                        del self._queues[model_code][:MAX_BATCH_SIZE]
                        
                    if batch:
                        asyncio.create_task(self._process_batch(model_code, batch))
                        
                await asyncio.sleep(MAX_WAIT_SECONDS)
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
            
            if isinstance(model, YOLODetector):
                pred_conf = config.get("confidence")
                if pred_conf is None:
                    pred_conf = config.get("confidence_threshold")
                pred_iou = config.get("nms_threshold")

                # Feature flag: ส่ง batch ให้ Triton เมื่อเปิด — มี dynamic batching
                # ระดับ engine ที่แชร์ระหว่าง worker ทุกตัว (Phase 4 plan)
                if triton_client.is_triton_enabled():
                    triton_results = await triton_client.predict_yolo(
                        frames,
                        conf_threshold=float(pred_conf or 0.25),
                        iou_threshold=float(pred_iou or 0.45),
                    )
                    if any(triton_results):
                        batch_results = triton_results
                    else:
                        # Triton fallback (server down / model missing) — กลับไปใช้ local
                        batch_results = await asyncio.to_thread(
                            model.predict_batch, frames, conf=pred_conf, iou=pred_iou
                        )
                else:
                    batch_results = await asyncio.to_thread(
                        model.predict_batch, frames, conf=pred_conf, iou=pred_iou
                    )
            elif isinstance(model, FaceRecognizer) or hasattr(model, "predict_batch"):
                # ส่งทั้ง batch เข้า predict_batch ใน thread เดียว — ลด overhead
                # ของการ schedule async-to-thread รายเฟรม (เร็วขึ้น ~20–40%
                # บนสตรีมใบหน้าหลาย pipeline พร้อมกัน)
                batch_results = await asyncio.to_thread(model.predict_batch, frames)
            else:
                batch_results = []
                for frame in frames:
                    res = await asyncio.to_thread(model.predict, frame)
                    batch_results.append(res)
                    
            for i, result in enumerate(batch_results):
                for d in result:
                    d["algorithm_code"] = model_code
                if not batch[i][1].done():
                    batch[i][1].set_result(result)
                    
        except Exception as e:
            logger.exception("Batch prediction error for %s", model_code)
            for item in batch:
                if not item[1].done():
                    item[1].set_exception(e)

global_batcher = InferenceBatcher()
