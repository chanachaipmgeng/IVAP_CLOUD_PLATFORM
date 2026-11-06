# IVAP AI Microservice

บริการ AI แยกจาก main API (object detection, face embedding, PPE) — รันเป็น container แยก scale ได้อิสระ

## โครงสร้าง

```
src/
├── main.py              # FastAPI app + middleware, include routers
├── config.py            # env config (แหล่งเดียวสำหรับ paths/keys)
├── face_service.py      # InsightFace (buffalo_l)
├── ppe_service.py       # YOLO PPE
├── smoke_service.py     # YOLO smoke/fire
└── routers/
    ├── health_router.py   # /, /health, /ready, /version
    ├── face_router.py     # /detect/faces, /face/embedding
    ├── ppe_router.py      # /detect/ppe
    ├── smoke_router.py    # /detect/smoke
    └── object_router.py   # /detect/objects (mock)
```

## Endpoints (สัญญา API)

| Method | Path | คำอธิบาย |
|--------|------|----------|
| GET | `/` | Service info |
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness (พร้อมรับ traffic) |
| GET | `/version` | เวอร์ชัน |
| POST | `/detect/objects` | Object detection — body: multipart `file` (image) |
| POST | `/detect/faces` | Face detection |
| POST | `/face/embedding` | สกัด face embedding (512-d) ด้วย **InsightFace (buffalo_l)** — เหมือน main API เดิม |
| POST | `/detect/ppe` | PPE detection — ใช้ **YOLO ppe_detection.pt** เดียวกับ main API (person, helmet, no_helmet, safety_vest, no_safety_vest) |
| POST | `/detect/smoke` | Smoke/fire detection — ใช้ **YOLO smoke_detection.pt** คืน `hazards[]` + `model_status` |

## รัน locally

```bash
cd IVAP_AI_SERVICE
pip install -r requirements.txt
uvicorn src.main:app --host 0.0.0.0 --port 5000
```

## รันด้วย Docker

- **Development:** อยู่ใน `docker-compose.yml` เป็น service `ai_engine` (พอร์ต 5000)
- **Production:** อยู่ใน `docker-compose.prod.yml` — main API ตั้ง `AI_SERVICE_URL=http://ai_engine:5000` แล้วเรียก microservice แทนรัน model ใน process

## Main API ใช้เมื่อไหร่

- ตั้ง `AI_SERVICE_URL` (เช่น `http://ai_engine:5000`) ใน env ของ main API
- ตั้ง `REMOTE_SMOKE_INFERENCE=true` → offload smoke/fire detection
- ตั้ง `REMOTE_FACE_INFERENCE=true` → offload face embedding
- ตั้ง `REMOTE_PPE_INFERENCE=true` → offload PPE detection
- ถ้าไม่ตั้ง `REMOTE_*_INFERENCE` main API จะใช้ model ใน process ตามเดิม
- ถ้า remote fail → fallback กลับ local อัตโนมัติ (ผ่าน `AIInferenceClient`)

## API Key Security

- ตั้ง `AI_SERVICE_API_KEY` ในทั้ง main API และ AI microservice
- เมื่อตั้งค่าแล้ว endpoints `/detect/*` และ `/face/*` จะต้องมี header `X-AI-Service-Key`
- endpoints `/health`, `/ready`, `/version` ไม่ต้องมี key

## Environment

| Variable | ค่าเริ่มต้น | คำอธิบาย |
|----------|-------------|----------|
| `PORT` | 5000 | พอร์ต server |
| `HOST` | 0.0.0.0 | Bind address |
| `AI_SERVICE_VERSION` | 1.0.0 | เวอร์ชันสำหรับ `/version` |
| `AI_SERVICE_API_KEY` | (ว่าง) | API key — ถ้าตั้งค่า จะ enforce บน `/detect/*` และ `/face/*` |
| `INSIGHTFACE_ROOT` | /app/models | โฟลเดอร์เก็บ InsightFace models |
| `PPE_MODEL_PATH` | /app/models/ppe_detection.pt | Path ไฟล์ YOLO PPE model |
| `PPE_CONFIDENCE_THRESHOLD` | 0.5 | Confidence threshold สำหรับ PPE detection |
| `SMOKE_MODEL_PATH` | /app/models/smoke_detection.pt | Path ไฟล์ YOLO smoke/fire model |
| `SMOKE_CONFIDENCE_THRESHOLD` | 0.7 | Confidence threshold สำหรับ smoke/fire detection |

**Docker:** ใช้ volume `./IVAP_SERVICE/models:/app/models` เพื่อให้ microservice อ่าน model files และ InsightFace ใช้โฟลเดอร์เดียวกัน

## Readiness Check

`GET /ready` ตรวจสอบว่ามี model file อย่างน้อย 1 ไฟล์ (PPE, smoke, หรือ InsightFace dir) — ถ้าไม่มีจะ return 503

## Tests

```bash
cd IVAP_AI_SERVICE
pip install pytest httpx
pytest tests/ -v
```

---

**อัปเดตล่าสุด:** เมษายน 2026
