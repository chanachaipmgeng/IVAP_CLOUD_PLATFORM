# Triton Model Repository

โฟลเดอร์นี้ถูก mount เป็น `/models` ใน container `triton` (ดู `docker-compose.yml`).

## เปิดใช้งาน Triton

1. Export โมเดลเป็น ONNX — รันในคอนเทนเนอร์ worker (มี ultralytics + onnx ครบ)
   แต่ worker **ไม่ได้ mount** `./triton/model_repository` จึงต้อง copy เข้า/ออก:
   ```powershell
   docker cp .\triton\model_repository ai_vision-worker-1:/tmp/model_repository
   docker compose exec worker python -m scripts.export_to_triton --output /tmp/model_repository --yolo-weight /app/.cache/yolo/yolov8n.pt
   docker cp ai_vision-worker-1:/tmp/model_repository/yolov8/1 .\triton\model_repository\yolov8\
   docker cp ai_vision-worker-1:/tmp/model_repository/insightface/1 .\triton\model_repository\insightface\
   ```
   ถ้า pip ใน image ติด PEP 668 ตอน ultralytics ขอ dependency เพิ่ม ให้
   `docker compose exec worker pip install --break-system-packages onnxscript onnxslim`
   (**ห้าม**ลง `onnxruntime` ตัว CPU — จะทับ `onnxruntime-gpu` ของ worker)
2. ตั้ง `INFERENCE_BACKEND=triton` ใน `.env` (repo root) แล้วรัน:
   ```bash
   docker compose --profile triton up -d triton
   docker compose up -d worker
   ```
3. ตรวจ: `docker logs ai_vision-triton-1` ต้องเห็น `insightface ... READY` และ
   `yolov8 ... READY`; ฝั่ง worker ดู counter
   `ai_vision_triton_face_embed_frames_total{backend="triton"}` ที่ `:9100/metrics`

### Gotchas ที่เจอจริง

- **GPU Blackwell (RTX 50xx / sm_120)**: ต้องใช้ image `25.01-py3` ขึ้นไป
  (compose ปักไว้ที่ `25.02-py3` = CUDA 12.8) — `24.10` จะ error
  `No supported GPU(s) detected` แล้ว restart loop.
- **w600k_r50.onnx ประกาศ output `[1,512]`** ทั้งที่ input เป็น dynamic batch —
  Triton ปฏิเสธเมื่อ `max_batch_size > 0`; `export_to_triton.py` patch dim แรก
  เป็น dynamic ให้อัตโนมัติแล้ว.
- **YOLO config `output0` ต้องตรงจำนวนคลาส** — `yolov8` = `dims: [84, -1]`
  (4+80); PPE `ivap_th_ppe_core_v1` = `dims: [7, -1]` (4+3: helmet/head/vest).
  Triton ไม่ยอม config หลวมกว่า ONNX (`[-1,-1]` โหลดไม่ขึ้น) และ **ห้าม** ใช้
  config ของ COCO กับ weight PPE.
- **Allowlist หลาย weight**: ตั้ง `TRITON_YOLO_WEIGHTS=yolov8n.pt,ivap_th_ppe_core_v1.pt`
  (comma-separated). ถ้าไม่ตั้ง ใช้ `TRITON_YOLO_WEIGHT` ตัวเดียว (default
  `yolov8n.pt`). Worker map basename → โฟลเดอร์ Triton ผ่าน
  `triton_yolo_model_name()` (`yolov8n.pt` → `yolov8`, อื่น ๆ → stem).
  Tracking ยังรัน local เสมอ.

### Export PPE YOLO เพิ่ม

```powershell
docker cp .\triton\model_repository ai_vision-worker-1:/tmp/model_repository
docker compose exec worker python -m scripts.export_to_triton `
  --output /tmp/model_repository `
  --yolo-weight /app/models_store/ivap_th_ppe_core_v1.pt `
  --yolo-model-name ivap_th_ppe_core_v1 `
  --skip-insightface
docker cp ai_vision-worker-1:/tmp/model_repository/ivap_th_ppe_core_v1/1 `
  .\triton\model_repository\ivap_th_ppe_core_v1\
```

แล้วตั้ง `TRITON_YOLO_WEIGHTS` ให้รวม `ivap_th_ppe_core_v1.pt` ก่อน restart worker.

## โครงสร้าง

```
model_repository/
├── yolov8/
│   ├── config.pbtxt          # dims [84, -1]
│   └── 1/
│       └── model.onnx
├── ivap_th_ppe_core_v1/
│   ├── config.pbtxt          # dims [7, -1] — PPE 3 classes
│   └── 1/
│       └── model.onnx        # export จาก ivap_th_ppe_core_v1.pt
└── insightface/
    ├── config.pbtxt
    └── 1/
        └── model.onnx
```

`config.pbtxt` ใน `yolov8/`, `ivap_th_ppe_core_v1/`, และ `insightface/` ถูกสร้าง
ไว้แล้ว — แค่ใส่ไฟล์ `model.onnx` ลงโฟลเดอร์ `1/` (Triton ใช้เลขเวอร์ชันเป็นชื่อโฟลเดอร์)

## Dynamic Batching

ทั้งสองโมเดลตั้ง `max_batch_size = 16` และ `preferred_batch_size = [4, 8, 16]`
รวม `max_queue_delay_microseconds = 50000` (50ms) เพื่อให้ Triton รอจังหวะรวม batch
จาก worker หลายตัว — เทียบเท่า `MAX_WAIT_SECONDS=0.05` ของ inference_batcher แต่
แชร์ระหว่าง worker process ได้ทุกตัว.

## InsightFace ผ่าน Triton — อะไรรันที่ไหน

เมื่อ `INFERENCE_BACKEND=triton`:

- **Detection (SCRFD `det_10g`) รัน local ใน worker ตามเดิม** — post-processing
  (anchor decode + NMS) ผูกกับโค้ด insightface จึงไม่ย้ายขึ้น server.
- **Recognition (ArcFace `w600k_r50`) รันบน Triton** — `FaceRecognizer` align
  หน้าเป็น crops 112x112 แล้วส่งทั้ง batch ให้โมเดล `insightface` ผ่าน sync gRPC
  (`worker/triton_client.py::predict_face_embeddings_sync`). Triton รวม batch
  ข้าม worker/pipeline ทุกตัว (true batching) — ส่วนนี้คือขั้นที่หนักสุดเมื่อ
  เฟรมมีหลายหน้า.
- **Fallback อัตโนมัติ**: ถ้า Triton ไม่พร้อม (server down / model ยังไม่ export /
  tritonclient ไม่มี) จะ fallback ไปใช้ recognition model ใน worker เอง พร้อม
  cooldown 30s ก่อน retry — ดูสัดส่วนได้จาก metric
  `ai_vision_triton_face_embed_frames_total{backend="triton"|"local_fallback"}`
  (worker :9100).

Input/output names ใน `insightface/config.pbtxt` (`input.1` / `683`) ตรงกับไฟล์
`w600k_r50.onnx` ของ bundle `buffalo_l` ที่ `export_to_triton.py` copy มา —
ถ้าเปลี่ยนไฟล์โมเดลต้องปรับ config.pbtxt และค่าคงที่ใน `triton_client.py` ให้ตรงกัน.
