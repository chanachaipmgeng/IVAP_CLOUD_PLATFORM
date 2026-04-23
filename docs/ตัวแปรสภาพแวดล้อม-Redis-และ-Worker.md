# ตัวแปรสภาพแวดล้อม Redis และ Worker

เอกสารนี้รวมค่าที่อ่านจาก **`backend/.env`** (หรือ environment ของ container) และคีย์ Redis ที่ระบบใช้

---

## 1. FastAPI — `app.core.config.Settings`

อ่านจาก `.env` (ดู `backend/.env.example` เป็นฐาน)

| ตัวแปร | ค่าเริ่มต้น / บังคับ | ความหมาย |
|--------|----------------------|-----------|
| `DATABASE_URL` | **บังคับ** | `postgresql+asyncpg://...` |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis หลัก |
| `SECRET_KEY` | **บังคับ** | ลงนาม JWT |
| `ALGORITHM` | `HS256` | อัลกอริทึม JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | อายุ token |
| `CORS_ORIGINS` | `["http://localhost:4200","http://localhost:4201"]` | รายการ origin (JSON list) — ต้องตรง scheme/host/port กับที่เบราว์เซอร์เปิดจริง (เช่น `ng serve` พอร์ต 4201 ใช้ **`http://`** ไม่ใช่ `https://`) |
| `APP_NAME` | ชื่อแอป | แสดงผล/metadata |
| `DEBUG` | `false` | โหมดดีบัก |
| `FACE_ENROLL_ALWAYS_QUEUE` | (ว่าง = ปิด) | ถ้าเป็น `1`/`true`/`yes` — **`user_service`** จะ enqueue งานลงทะเบียนใบหน้าเข้า **`ai_vision:face_enroll_queue`** เสมอ (ไม่รัน InsightFace บน API แม้มีไลบรารี) — ถ้าไม่ตั้ง ระบบจะรันบน API เมื่อ InsightFace พร้อม มิฉะนั้นจะ fallback ไปคิวเดียวกัน |
| `FLOOR_PLAN_DIR` | `/app/floor_plans` | ที่เก็บไฟล์แผนชั้น E-Map — mount volume **`floor_plans`** ใน Compose |
| `CAMERA_STREAMS_DIR` | `/app/camera_streams` | ที่เก็บไฟล์วิดีโอที่อัปโหลดสำหรับกล้อง `protocol=file` — mount **`camera_streams`** ทั้ง **api** และ **worker** |
| `SMTP_HOST` | (ว่าง = ปิดการส่งอีเมลจาก API) | โฮสต์ SMTP — ใช้เมื่อ tenant เปิด **`notification_channels.email`** ใน Settings |
| `SMTP_PORT` | `587` | พอร์ต SMTP |
| `SMTP_USER` | (ว่าง) | ผู้ใช้ SMTP (login) |
| `SMTP_PASSWORD` | (ว่าง) | รหัสผ่าน SMTP |
| `SMTP_FROM` | (ว่าง = ใช้ `SMTP_USER`) | ค่า **From** ในจดหมาย |
| `PLAYGROUND_JOB_TIMEOUT_SEC` | `120` | วินาทีที่ API รอผล Playground จาก Redis หลังคิวงานไป worker (ดู `app.core.config.Settings`) |
| `PLAYGROUND_DIR` | `/app/playground` | โฟลเดอร์รูป pending + ผล annotate — ต้อง **mount เดียวกัน** บน **api** และ **worker** (Compose: volume `playground`) |
| `DATASETS_DIR` | `/app/datasets` | ที่เก็บชุดข้อมูล AI Studio (`dataset_service`) — ต้อง **mount เดียวกัน** บน **api**, **worker**, และ **training-worker** (Compose: volume `datasets`) |
| `CURRENT_USER_CACHE_TTL_SECONDS` | `120` | อายุแคช Redis **`ai_vision:current_user:{user_id}`** ที่ใช้ลดการอ่าน `users` ซ้ำใน **`get_current_user`** |
| `DASHBOARD_AGGREGATES_CACHE_TTL_SECONDS` | `30` | อายุแคช Redis คีย์ prefix **`ai_vision:dashboard_agg:`** สำหรับ **`GET /dashboard/aggregates`** — คีย์รวมพารามิเตอร์ตัวกรองและ **`heatmap_timezone`** (ดังนั้นเปลี่ยนโซนแล้วไม่ชนแคชของโซนเดิม) |
| `MODELS_STORE_DIR` | (ว่าง = ใช้ค่าเริ่มใน `model_files`) | โฟลเดอร์เก็บไฟล์น้ำหนักบนเครื่อง — ใช้ในเทสและอัปโหลด; ให้สอดคล้อง **`MODELS_DIR`** ของ worker (`/app/models_store` ใน Compose) |

---

## 2. Worker — `worker.config.WorkerSettings`

โหลดจาก `.env` เดียวกัน (`extra="ignore"` ทนต่อตัวแปรที่ไม่รู้จัก)

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|--------|-------------|-----------|
| `DATABASE_URL` | บังคับ | Worker ใช้แปลงเป็น `postgresql://` ใน `face_matcher` (sync) |
| `REDIS_URL` | `redis://localhost:6379/0` | คิว + Pub/Sub |
| `WORKER_CONCURRENCY` | `4` | จำนวน pipeline พร้อมกันสูงสุด (ตามการใช้ใน `main.py`) |
| `FRAME_INTERVAL_MS` | `33` | ช่วงเฟรม (~30 FPS สูงสุดตามการคำนวณ) |
| `MAX_RETRY_ATTEMPTS` | `5` | reconnect สตรีม |
| `RETRY_DELAY_SECONDS` | `3` | หน่วงก่อน retry |
| `DEFAULT_CONFIDENCE_THRESHOLD` | `0.5` | threshold detection |
| `DEFAULT_NMS_THRESHOLD` | `0.4` | NMS |
| `MODELS_DIR` | `/app/models_store` | ที่เก็บไฟล์โมเดล |
| `DATASETS_DIR` | `/app/datasets` | ต้องตรงกับ API — อ่านชุดข้อมูลเทรนจากดิสก์ (path ใน DB ใต้โฟลเดอร์นี้) |
| `WORKER_DEVICE` | `cuda:0` | `cpu` หรือ `cuda:0` — Compose override ใน `docker-compose.worker-cpu.yml` |

---

## 3. งานทำความสะอาดข้อมูล

| ตัวแปร | ค่าเริ่มต้น | ที่กำหนด |
|--------|-------------|----------|
| `DATA_RETENTION_DAYS` | `30` | `app/services/data_cleanup.py` — ลบอีเวนต์และมีเดียเก่า |

---

## 4. Feature flags (สตริง env — เปิดเมื่อเป็น true/1/yes/on)

ค่าเริ่มต้นถ้าไม่ตั้ง: **เปิด** (`feature_flags.py`)

| ตัวแปร | ความหมาย (เจตนา) |
|--------|-------------------|
| `ENABLE_FACE_RECOGNITION` | ฟีเจอร์จดจำใบหน้า |
| `ENABLE_AI_STUDIO` | AI Studio |
| `ENABLE_VIDEO_ANALYTICS` | วิเคราะห์วิดีโอ |
| `ENABLE_LINE_NOTIFY` | LINE Notify |
| `ENABLE_WEBHOOK` | Webhook |
| `ENABLE_TRAINING` | งานฝึกโมเดล |

Superadmin จัดการ flags ผ่าน API: `GET/PUT /api/v1/superadmin/feature-flags`

---

## 5. Redis — คีย์และช่องหลัก

| คีย์ / รูปแบบ | การใช้งาน |
|---------------|-----------|
| `ai_vision:task_queue` | คิวงาน Inference Worker (BLPOP) |
| `ai_vision:playground_queue` | คิว **AI Studio Playground** — API `RPUSH` JSON (job_id, algorithm, confidence, model_path, pending_rel); worker **`playground_consumer`** `BLPOP` แล้วอ่านไฟล์จาก `PLAYGROUND_DIR/pending/` |
| `ai_vision:playground_result:{job_id}` | ผล inference (JSON) — worker `SET` + TTL; API อ่านแล้ว `DELETE` |
| `ai_vision:face_enroll_queue` | คิวงานประมวลผล embedding ลงทะเบียนใบหน้า (RPUSH จาก API — **Inference Worker** รัน `process_face_enroll_tasks` / `face_enroll_consumer`) |
| `ai_vision:training_queue` | คิวงาน Training Worker |
| `ai_vision:training_progress:{job_id}` | ความคืบหน้าฝึก (Redis key) |
| `ai_vision:events` | **Pub/Sub** — worker publish อีเวนต์; API consume |
| `ai_vision:stream:{pipeline_id}` | คำนำหน้า Pub/Sub สตรีมเฟรม (ตาม `STREAM_CHANNEL_PREFIX`) |
| `ai_vision:browser_feed_meta:{feed_id}` | JSON `{company_id, camera_id}` — ยืนยันสิทธิ์ **WS browser-ingest**; TTL 86400 วินาที (ต่ออายุเมื่อเชื่อมต่อ) |
| `ai_vision:browser_ingest:{feed_id}` | **List** — JPEG bytes จากเบราว์เซอร์ (`LPUSH` + `LTRIM` จำกัดความยาว); worker pipeline `protocol=browser` ใช้ **`BRPOP`** |
| `ai_vision:pipeline_status:{pipeline_id}` | สถานะ pipeline ในแคช |
| `ai_vision:worker_heartbeat:{worker_id}` | heartbeat worker |
| `ai_vision:current_user:{user_id}` | แคชข้อมูลผู้ใช้สำหรับ **`get_current_user`** — ล้างเมื่อแก้ผู้ใช้ (`invalidate_cached_user`) |
| `ai_vision:dashboard_agg:*` | แคชผลรวม **`/dashboard/aggregates`** (พารามิเตอร์กรอง + ช่วงวัน) |

แคช HTTP (fastapi-cache2) ใช้ Redis backend ตามการตั้งค่าในแอป

---

## 6. Docker Compose — พอร์ตบริการ (ค่าเริ่มต้น)

| บริการ | พอร์ตโฮสต์ |
|--------|------------|
| frontend | 4200 → 80 |
| api | 8000 |
| postgres | 5432 |
| redis | 6379 |
| prometheus | 9090 |
| grafana | 3000 |

**Grafana:** ใน compose ใช้ `${GRAFANA_PASSWORD:-admin}` — ตั้งค่าใน `.env` ที่ root

### Docker Compose — Secrets (ตัวแปรใหม่ใน `.env` ที่ root)

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|--------|-------------|-----------|
| `POSTGRES_USER` | `ai_vision_user` | Postgres user |
| `POSTGRES_PASSWORD` | `ai_vision_pass` | Postgres password — **เปลี่ยนใน production** |
| `POSTGRES_DB` | `ai_vision_db` | Postgres database name |
| `REDIS_PASSWORD` | (ว่าง = ไม่มี auth) | ถ้าตั้งค่า Redis จะเปิด `--requirepass` |
| `GRAFANA_PASSWORD` | `admin` | Grafana admin password |

---

## 7. Volumes ที่สำคัญ

| Volume | ใช้กับ |
|--------|--------|
| `pgdata` | ข้อมูล PostgreSQL |
| `redisdata` | ข้อมูล Redis |
| (bind mount) | **`./models` → `/app/models_store`** บน **worker** และ **training-worker** — ไฟล์ `.pt` บนโฮสต์ (ไม่ใช่ named volume `ai_models`) |
| `snapshots`, `clips` | ภาพและคลิปจากอีเวนต์ |
| `datasets` | ชุดภาพ AI Studio |
| `playground` | ไฟล์ Playground — **api** (เขียน pending + เสิร์ฟ `/playground/*`) และ **worker** (อ่าน pending + เขียนรูปผล) ต้อง mount **ชุดเดียวกัน** |
| `floor_plans` | รูปแผนชั้น E-Map (`POST /locations/{id}/floor-plan`) |
| `camera_streams` | ไฟล์วิดีโอที่อัปโหลดสำหรับกล้องแบบ `protocol=file` (แชร์ API + Worker) |
| `prometheusdata`, `grafanadata` | monitoring |

เอกสารที่เกี่ยวข้อง: [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) · [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md)
