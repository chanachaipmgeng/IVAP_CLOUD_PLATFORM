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
| `SPATIAL_HEATMAP_CACHE_TTL_SECONDS` | `60` | TTL Redis cache (prefix `ai_vision:spatial_analytics:`) สำหรับ **`GET /dashboard/spatial-heatmap`** + **`/dwell-time`**; `0` = ปิด |
| `ENABLE_EVENTS_PARTITION_MAINTENANCE` | `1` | เปิด/ปิด background task `events_partition_maintenance` (สร้าง partition รายเดือนล่วงหน้า) |
| `EVENTS_PARTITION_CHECK_INTERVAL_SECONDS` | `21600` (6 ชม.) | คาบเช็ค partition |
| `EVENTS_PARTITION_LOOKAHEAD_MONTHS` | `3` | จำนวนเดือนล่วงหน้าที่สร้าง partition |
| `ENABLE_HEATMAP_MV_REFRESH` | `1` | เปิด/ปิด background task `heatmap_mv_refresh` (`REFRESH MATERIALIZED VIEW CONCURRENTLY`) |
| `HEATMAP_MV_REFRESH_INTERVAL_SECONDS` | `300` | คาบรีเฟรช MV `events_heatmap_daily` |
| `ENABLE_KAFKA_BROKER` | `0` | เปิด aiokafka producer/consumer (mirror events ไป Kafka topics) |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` | host:port ของ Kafka cluster |
| `KAFKA_TOPIC_EVENTS` | `ai_vision.events` | Topic สำหรับ events |
| `KAFKA_TOPIC_PIPELINE_STATUS` | `ai_vision.pipeline_status` | Topic สำหรับ pipeline status |
| `KAFKA_TOPIC_EVENTS_DLQ` | `ai_vision.events_dlq` | DLQ topic |
| `ENABLE_CLICKHOUSE_ANALYTICS` | `0` | เปิด ClickHouse client + route heatmap range > 7 วันไป ClickHouse |
| `CLICKHOUSE_URL` | `http://clickhouse:8123` | URL ClickHouse HTTP |
| `CLICKHOUSE_DATABASE` | `ai_vision` | ฐานข้อมูล ClickHouse |
| `CLICKHOUSE_USER` / `CLICKHOUSE_PASSWORD` | (ว่าง) | credentials (default user) |
| `ENABLE_RBAC_AUTH` | `1` | เปิด strict RBAC — endpoint ใช้ **`require_permission`**; frontend อ่าน **`rbac_auth`** จาก **`GET /system/features`** |
| `ENABLE_SSO_LOGIN` | `0` | เปิด OIDC/SAML discover + callback (`/auth/sso/*`) |
| `ENABLE_DATA_EXPORT_WORKER` | `1` | background worker ประมวลผล **`data_export_jobs`** |

**หลัง migrate governance:** รัน **`python -m scripts.backfill_rbac`** (หรือให้ API Docker entrypoint รันให้) เพื่อ seed `roles` + `user_role_assignments` จาก legacy `users.role`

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
| `ENABLE_HW_DECODE` | `1` (GPU compose; `0` on `docker-compose.worker-cpu.yml`) | เปิด PyAV + NVDEC ใน `hw_video_capture.open_capture()` (RTSP/RTMP); fallback OpenCV เมื่อ HW ไม่พร้อม. Code default ยังเป็น `0` ถ้าไม่ตั้ง env — Compose GPU ตั้ง `:-1` |
| `HW_DECODE_DEVICE` | `cuda` | อุปกรณ์ที่ใช้กับ PyAV hwaccel (`cuda` / `cpu`) |
| `ENABLE_MEDIAMTX_PUBLISH` | `0` | Worker push annotated frame ผ่าน `ffmpeg` ไปยัง MediaMTX RTSP (`mediamtx_publisher`) |
| `MEDIAMTX_RTSP_URL` | `rtsp://mediamtx:8554` | Base URL ของ MediaMTX RTSP server |
| `MEDIAMTX_ENCODER` | `auto` | `auto` = ลอง `h264_nvenc` ก่อน, fallback `libx264 -preset ultrafast`; ค่าอื่น = บังคับ encoder นั้น |
| `MEDIAMTX_BITRATE` | `2500k` | บิตเรตที่ตั้งให้ ffmpeg |
| `INFERENCE_BACKEND` | `local` | `triton` = YOLO (เฉพาะ weight ที่ตรง `TRITON_YOLO_WEIGHT`, ไม่เปิด tracking) + InsightFace recognition ผ่าน Triton gRPC; detect (SCRFD) ยัง local; fallback local เมื่อ Triton ติดต่อไม่ได้ (cooldown 30s) |
| `TRITON_URL` | `triton:8001` | host:port ของ Triton gRPC |
| `TRITON_YOLO_WEIGHT` | `yolov8n.pt` | basename ของ YOLO weight ที่ export ขึ้น Triton — detector อื่น (เช่น PPE platform) รัน local เสมอ |
| `TRITON_FACE_MODEL` | `insightface` | ชื่อโมเดล recognition บน Triton model repository |
| `AI_CORE_MGMT_URL` | ว่าง | เมื่อตั้งคู่กับ `AI_CORE_API_KEY` ปลั๊กอิน `text_recognition` ส่ง JPEG ไป `{AI_CORE_MGMT_URL}/v1/core/ocr`; ไม่ตั้งหรือ core ล้ม คืนข้อความว่าง |
| `AI_CORE_API_KEY` | ว่าง | `X-API-Key` ของ core; worker อ่านจาก `backend/.env` |
| `ENABLE_KAFKA_BROKER` | `0` | เปิด `kafka_publisher` mirror payload ไปยัง Kafka |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` | (เหมือนฝั่ง API) |

---

## 3. งานทำความสะอาดข้อมูล

| ตัวแปร | ค่าเริ่มต้น | ที่กำหนด |
|--------|-------------|----------|
| `DATA_RETENTION_DAYS` | `30` | `app/services/retention_policy.py` (API leader-gated) — ลบอีเวนต์/มีเดียเก่า + orphan sweeps รวม `camera_previews` |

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
| `ai_vision:spatial_analytics:*` | แคชผล **`/dashboard/spatial-heatmap`** + **`/dwell-time`** (key = sha1 ของพารามิเตอร์, TTL `SPATIAL_HEATMAP_CACHE_TTL_SECONDS`) |

แคช HTTP (fastapi-cache2) ใช้ Redis backend ตามการตั้งค่าในแอป

---

## 6. Kafka topics (เมื่อ `ENABLE_KAFKA_BROKER=1`)

| Topic | ใช้กับ |
|-------|--------|
| `ai_vision.events` | Worker `kafka_publisher.publish_event()` mirror payload จาก Redis pub/sub; API `event_consumer.consume_events_kafka()` consume (group_id `event_consumer_kafka`) เพื่อ persist + notify |
| `ai_vision.pipeline_status` | Status messages (queued/starting/running/error/stopped/PIPELINE_HEALTH_DEGRADED) |
| `ai_vision.events_dlq` | Dead letter queue — มีไว้สำหรับ payload ที่ persist ไม่สำเร็จ |

ClickHouse `events_kafka` (Kafka engine table) subscribe topic `ai_vision.events` → MV → `events_olap` (ReplacingMergeTree) → `events_heatmap_daily` (AggregatingMergeTree)

---

## 7. Docker Compose — พอร์ตบริการ (ค่าเริ่มต้น)

| บริการ | พอร์ตโฮสต์ | หมวด |
|--------|------------|------|
| frontend | 4200 → 80 | Core |
| api | 8000 | Core |
| postgres | 5432 | Core |
| pgbouncer | (internal alias `pgbouncer:5432`) | Core |
| redis | 6379 | Core |
| mediamtx | 8554 (RTSP) / 8889 (WebRTC/WHEP) | Core |
| prometheus | 9090 | Core |
| grafana | 3000 | Core |
| triton | 8001 (gRPC) / 8000 (HTTP) | Optional |
| kafka | 9092 | Optional |
| clickhouse | 8123 (HTTP) / 9000 (native) | Optional |

**Grafana:** ใน compose ใช้ `${GRAFANA_PASSWORD:-admin}` — ตั้งค่าใน `.env` ที่ root. **PgBouncer:** อยู่ใน internal network ไม่ expose ไปโฮสต์

### Docker Compose — Secrets (ตัวแปรใหม่ใน `.env` ที่ root)

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|--------|-------------|-----------|
| `POSTGRES_USER` | `ai_vision_user` | Postgres user |
| `POSTGRES_PASSWORD` | `ai_vision_pass` | Postgres password — **เปลี่ยนใน production** |
| `POSTGRES_DB` | `ai_vision_db` | Postgres database name |
| `REDIS_PASSWORD` | (ว่าง = ไม่มี auth) | ถ้าตั้งค่า Redis จะเปิด `--requirepass` |
| `GRAFANA_PASSWORD` | `admin` | Grafana admin password |

---

## 8. Volumes ที่สำคัญ

| Volume | ใช้กับ |
|--------|--------|
| `pgdata` | ข้อมูล PostgreSQL |
| `redisdata` | ข้อมูล Redis |
| (bind mount) | **`./models` → `/app/models_store`** บน **worker** และ **training-worker** — ไฟล์ `.pt` บนโฮสต์ (ไม่ใช่ named volume `ai_models`) |
| (bind mount) | **`./triton/model_repository` → `/models`** บน **`triton`** เท่านั้น (worker ไม่ mount) — export ใน worker แล้ว `docker cp` กลับโฮสต์; คู่มือ `triton/model_repository/README.md` |
| `snapshots`, `clips` | ภาพและคลิปจากอีเวนต์ |
| `datasets` | ชุดภาพ AI Studio |
| `playground` | ไฟล์ Playground — **api** (เขียน pending + เสิร์ฟ `/playground/*`) และ **worker** (อ่าน pending + เขียนรูปผล) ต้อง mount **ชุดเดียวกัน** |
| `floor_plans` | รูปแผนชั้น E-Map (`POST /locations/{id}/floor-plan`) |
| `camera_streams` | ไฟล์วิดีโอที่อัปโหลดสำหรับกล้องแบบ `protocol=file` (แชร์ API + Worker) |
| `kafka_data` | KRaft metadata + log segments (เมื่อเปิด Kafka) |
| `clickhouse_data` | ข้อมูล ClickHouse OLAP (เมื่อเปิด) |
| `prometheusdata`, `grafanadata` | monitoring |

เอกสารที่เกี่ยวข้อง: [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) · [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md)
