# Triton Model Repository

โฟลเดอร์นี้ถูก mount เป็น `/models` ใน container `triton` (ดู `docker-compose.yml`).

## เปิดใช้งาน Triton (Phase 4 plan)

1. Export โมเดล `.pt` ของคุณเป็น ONNX:
   ```bash
   python -m backend.scripts.export_to_triton --output ./triton/model_repository
   ```
2. รัน Triton service ผ่าน profile:
   ```bash
   docker compose --profile triton up -d triton
   ```
3. ตั้ง env ของ worker:
   ```bash
   INFERENCE_BACKEND=triton TRITON_URL=triton:8001 docker compose up -d worker
   ```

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
