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

สถานะเครื่องพัฒนา 20 ธ.ค. 2026: ทั้ง `yolov8/1/model.onnx` และ `insightface/1/model.onnx` ถูก export แล้ว, คอนเทนเนอร์ `ai_vision-triton-1` ขึ้นด้วย profile `triton`, และ worker ใช้ recognition ผ่าน Triton (`backend="triton"`) น้ำหนัก PPE / custom และ YOLO ที่เปิด tracking ยังรัน local

### Gotchas ที่เจอจริง

- **GPU Blackwell (RTX 50xx / sm_120)**: ต้องใช้ image `25.01-py3` ขึ้นไป
  (compose ปักไว้ที่ `25.02-py3` = CUDA 12.8) — `24.10` จะ error
  `No supported GPU(s) detected` แล้ว restart loop.
- **w600k_r50.onnx ประกาศ output `[1,512]`** ทั้งที่ input เป็น dynamic batch —
  Triton ปฏิเสธเมื่อ `max_batch_size > 0`; `export_to_triton.py` patch dim แรก
  เป็น dynamic ให้อัตโนมัติแล้ว.
- **YOLO config `output0` ต้อง `dims: [84, -1]`** (fix 84 = 4 bbox + 80 คลาสของ
  yolov8n) — Triton ไม่ยอมให้ config หลวมกว่า ONNX (`[-1,-1]` จะโหลดไม่ขึ้น).
- **Triton โฮสต์ YOLO weight เดียว**: worker route ไป Triton เฉพาะ detector
  ที่ใช้ weight ตรงกับ `TRITON_YOLO_WEIGHT` (default `yolov8n.pt`) และไม่เปิด
  tracking — custom/platform PPE weights รัน local เสมอ (ดู
  `triton_client.yolo_eligible`).

## โครงสร้าง

```
model_repository/
├── yolov8/
│   ├── config.pbtxt
│   └── 1/
│       └── model.onnx
└── insightface/
    ├── config.pbtxt
    └── 1/
        └── model.onnx
```

`config.pbtxt` ใน `yolov8/` และ `insightface/` ถูกสร้างไว้แล้ว — แค่ใส่ไฟล์
`model.onnx` ลงโฟลเดอร์ `1/` (Triton ใช้เลขเวอร์ชันเป็นชื่อโฟลเดอร์)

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
