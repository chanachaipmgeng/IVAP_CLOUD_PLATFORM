# โครงสร้างโฟลเดอร์ Repository (ภาพรวม)

รากโปรเจ็กต์รวม stack เต็ม — อ้างอิงคู่กับ `README.md` และ Compose

---

## 1. ไฟล์ Compose และ Infrastructure

| ไฟล์ | หน้าที่ |
|------|--------|
| `docker-compose.yml` | Full stack + GPU worker + training-worker + **`pgbouncer` + `mediamtx`** + optional services (**`triton`, `kafka`, `clickhouse`**) + healthchecks + env var secrets |
| `docker-compose.worker-cpu.yml` | Override **worker + training-worker** เป็น CPU |
| `.env.example` | ตัวอย่าง environment variables สำหรับ production (รวม feature flags ทั้งหมด) |
| `.github/workflows/ci.yml` | CI pipeline: lint → test → build Docker images |
| `scripts/backup.sh` | Backup database + media volumes |
| `scripts/restore.sh` | Restore from backup |
| `prometheus/prometheus.yml` | กำหนด scrape targets |
| **`triton/model_repository/`** | Triton model repository — `yolov8/config.pbtxt`, `insightface/config.pbtxt`, + README. ใช้ `scripts/export_to_triton.py` สร้าง ONNX |
| **`clickhouse/init.sql`** | Schema bootstrap — `events_olap` (ReplacingMergeTree) + `events_kafka` (Kafka Engine) + MV `events_kafka_mv` + AggregatingMergeTree `events_heatmap_daily` |

---

## 2. `frontend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `Dockerfile` | build Angular + Nginx |
| `nginx.conf` | SPA + proxy API/WS |
| `.postcssrc.json` | Tailwind v4 PostCSS |
| `src/app/` | แอปหลัก (core, layouts, features, shared) — superadmin: `audit-logs/`, `feature-flags/`; settings: `api-key-created-dialog` |
| **`src/app/core/stores/`** | **NgRx SignalStore** — `alarm.store.ts`, `company.store.ts`, `pipeline.store.ts` (ใช้ `@ngrx/signals`) |
| `src/tailwind.css` | `@import "tailwindcss"` |
| `src/assets/i18n/` | `en.json`, `th.json` — รวม `VIDEO_WALL.LOADING_SLOT` สำหรับ `@defer` placeholder |

---

## 3. `backend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `app/main.py` | FastAPI entry, lifespan, health, metrics; lifespan spawn `event_consumer`, `events_partition_maintenance`, `heatmap_mv_refresh`, optional Kafka consumer |
| `app/api/v1/` | router รวม + `endpoints/*.py` (15 routers) |
| `app/services/` | ธุรกิจ 22+ modules (redis, event_consumer, embedding, ai_studio, audit, api_key, dashboard, **`spatial_analytics_service`**, **`events_partition_maintenance`**, **`heatmap_mv_refresh`**, **`kafka_broker`**, **`clickhouse_client`**, …) |
| `app/models/` | SQLAlchemy ORM |
| `app/schemas/` | Pydantic |
| `app/middlewares/` | logging, security, request id, … |
| `alembic/` | migration — head **`028_enterprise_governance`** (001–028) |
| `scripts/` | seed, seed_mockup, seed_algorithms, **`export_to_triton.py`** (สร้าง ONNX ลง `triton/model_repository/`) |
| `tests/` | pytest (**290+** tests รวม `test_enterprise_quotas`, `test_enterprise_p3_p5`, `test_stream_url_auth`, `test_enterprise_phases`, `test_pipelines_bulk`, `test_training_resume`) |
| `worker/` | inference + training + `pipeline_runner` (รวม **`protocol=browser`** ingest loop, MediaMTX publish, Kafka mirror), `face_matcher`, **`hw_video_capture`** (PyAV+NVDEC/OpenCV), **`mediamtx_publisher`** (ffmpeg/nvenc), **`triton_client`** (gRPC), **`kafka_publisher`** (aiokafka), `inference_batcher`, `app.utils.browser_feed` (import จาก worker) |
| `models/` (ราก repo) | น้ำหนัก `.pt` — mount เข้า worker เป็น **`/app/models_store`**; seed mockup ลงทะเบียนเฉพาะไฟล์ที่มีจริง |
| `Dockerfile` | API image |
| `Dockerfile.worker` / `Dockerfile.worker.cpu` | Worker images — **เพิ่ม FFmpeg + libav dev headers สำหรับ PyAV** |
| `requirements*.txt` | แยก API vs worker GPU/CPU; **เพิ่ม `aiokafka`, `clickhouse-connect`** (API) และ **`av`, `aiokafka`, `tritonclient[grpc]`** (worker) |

---

## 4. `docs/` (ภาษาไทย)

ดัชนีทั้งหมด: [README.md](./README.md)

---

## 5. `.cursor/rules/`

กฎสำหรับ AI/IDE — สรุป convention โปรเจ็กต์ (overview, backend, frontend, worker, API, DB, testing)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md)
