# IVAP_CLOUD_PLATFORM

**Intelligent Video Analytics Platform** -- แพลตฟอร์มวิเคราะห์ภาพวิดีโอจากกล้องวงจรปิดอัจฉริยะแบบ Multi-Tenant SaaS

## Overview

ระบบ AI Camera Vision ที่รองรับลูกค้าหลายบริษัทในระบบเดียว (Multi-Tenant) สามารถจับคู่กล้อง RTSP กับโมเดล AI ได้อย่างยืดหยุ่น พร้อมขยายสเกลผ่าน Docker containers รองรับ GPU acceleration สำหรับ AI inference

**เอกสารภาษาไทย (ชุดครบ):** [docs/README.md](docs/README.md) — สถาปัตยกรรม ติดตั้ง/ดีพลอย คู่มือผู้ดูแล แก้ปัญหา **+ อ้างอิง API/WebSocket ฉบับเต็ม หน้า Frontend ฐานข้อมูล Env/Redis Worker ความปลอดภัย/Ops และแผนที่ repo**

**Product Hub (HTML):** [docs/product-hub/ivap-product-overview.html](docs/product-hub/ivap-product-overview.html) — Overview, Architecture, Tech Stack, **~50 หน้าจอ** + hover (purpose/usage); แคป `scripts/capture-product-hub-screenshots.ps1` · [Plan Kanban](docs/plan-hub/ivap-plan-kanban.html)

**งานที่ยังไม่ทำ (ops / โมเดล / เอกสารลูกค้า):** [docs/สถานะงานที่เหลือ.md](docs/สถานะงานที่เหลือ.md) — แหล่งความจริงเดียวของ backlog go-live

**Model registry + S3 media path:** [docs/model-registry.md](docs/model-registry.md) · model card template [docs/model-cards/TEMPLATE.md](docs/model-cards/TEMPLATE.md) · MinIO/S3 [docs/media-storage-s3.md](docs/media-storage-s3.md)

## Architecture

```
┌─────────────────┐     ┌──────────────────────────────┐
│  Angular 21      │────▶│  FastAPI Backend              │
│  Signals+Zoneless│◀────│  (API Gateway + WebSocket)    │
│  Material + TW4  │     └──────┬──────────┬────────────┘
└─────────────────┘            │          │
                    ┌──────────▼──┐  ┌────▼────────────┐
                    │ PostgreSQL   │  │ Redis            │
                    │ + pgvector   │  │ Pub/Sub + Queue  │
                    └─────────────┘  └────┬────────────┘
                                          │
                              ┌───────────▼───────────┐
                              │   AI Worker Farm       │
                              │  (YOLO, InsightFace)   │
                              │  GPU-accelerated       │
                              └───────────────────────┘
```

## Tech Stack

| Layer       | Technology                                     |
|-------------|------------------------------------------------|
| Frontend    | Angular 21 + Angular Material + TailwindCSS v4 |
| Reactivity  | Angular Signals + Zoneless Change Detection (no zone.js) |
| State       | **NgRx SignalStore** (`@ngrx/signals`) — `AlarmStore` / `CompanyStore` / `PipelineStore` |
| UX/UI       | **M3 app shell** (`.ivap-app-shell`) + **hybrid brand motion** (`ivap-brand-motion`); dark/light via `ThemeService`; skeleton loaders, **`@defer (on viewport)`** + **`cdk-virtual-scroll`** — ดู [`docs/frontend-ui-chrome.md`](docs/frontend-ui-chrome.md) |
| Charts      | ECharts (ngx-echarts)                          |
| Video       | **HLS.js** ใน `Html5VideoSurface` (`.m3u8` + `html5HlsMode`) + WebSocket binary JPEG (pipeline / camera preview; auto-reconnect) + optional **MediaMTX WebRTC/WHEP** |
| Export      | xlsx (Excel) + jsPDF (PDF reports)             |
| Webcam      | ngx-webcam (face enrollment capture)           |
| i18n        | ngx-translate (Thai / English)                 |
| Toast       | ngx-toastr (notifications)                     |
| Backend     | FastAPI (Python 3.12, fully async)              |
| Database    | PostgreSQL 16 + pgvector + **PgBouncer**; `events` PARTITION BY RANGE monthly + `events_heatmap_daily` MV (migrations 008–010) |
| Cache/Queue | Redis 7 (Pub/Sub + Task Queue + fastapi-cache2)|
| Durable Broker | **Kafka 3.7 KRaft** via `aiokafka` — optional, `ENABLE_KAFKA_BROKER=1` |
| OLAP        | **ClickHouse 24.10** subscribe `ai_vision.events` via Kafka Engine — optional, `ENABLE_CLICKHOUSE_ANALYTICS=1` |
| AI Runtime  | PyTorch nightly (CUDA 12.8), OpenCV, Ultralytics YOLO, InsightFace; **PyAV+NVDEC** (`ENABLE_HW_DECODE=1`) |
| Inference Server | **NVIDIA Triton 25.02** (optional profile `triton`, `INFERENCE_BACKEND=triton`; Blackwell/RTX 50xx ต้อง ≥25.01) |
| Streaming Gateway | **MediaMTX** — worker push annotated frames via `ffmpeg/h264_nvenc` (`ENABLE_MEDIAMTX_PUBLISH=1`) |
| GPU         | NVIDIA CUDA 12.8 + cuDNN (nvidia/cuda base image)                 |
| Security    | JWT (PyJWT, `kid` key rotation) + bcrypt + slowapi (Rate Limiting) |
| ORM         | SQLAlchemy 2.0 (Async + asyncpg)               |
| Migration   | Alembic (Async) — head **`045_model_registry_governance`** (RLS `042`, MFA `043`, geo `044`, model registry `045`) |
| Monitoring  | Prometheus + Grafana (docker-compose)          |
| Deploy      | Docker Compose + NVIDIA Container Toolkit (GPU worker)             |

## Project Structure

```
IVAP_CLOUD_PLATFORM/
├── frontend/                         # Angular 21 **Nx monorepo** (`apps/frontend`) — Zoneless + Signals
│   ├── src/app/
│   │   ├── core/                     # Shared core module
│   │   │   ├── models/               #   TypeScript interfaces (7 model files incl. ai-studio)
│   │   │   ├── services/             #   API services (auth, users/face, events, websocket, ai-studio, api-key, rbac, enterprise, superadmin-platform, …)
│   │   │   ├── guards/               #   Route guards (auth, superadmin, tenant, permission, companyAdmin)
│   │   │   └── interceptors/         #   HTTP interceptor (JWT Bearer)
│   │   ├── layouts/                  # Page layouts (M3 app shell — Clean SaaS)
│   │   │   ├── superadmin-layout/    #   SOC-style dark with purple accents
│   │   │   └── tenant-layout/        #   Cool slate + teal + signal-based alerts
│   │   ├── features/                 # Feature modules (lazy-loaded, all use Signals)
│   │   │   ├── login/                #   Login page
│   │   │   ├── dashboard/            #   Dashboard with ECharts
│   │   │   ├── command-center/       #   Map | Wall hub (`/app/command-center/map` · `/wall`)
│   │   │   ├── superadmin/           #   Companies, **platform-users**, global models, system health, observability, audit-logs, feature-flags
│   │   │   ├── locations/            #   Location management + E-Map (`emap-location`, `/app/locations/:id/map`)
│   │   │   ├── cameras/              #   Camera management; **grid** — พรีวิวทุกการ์ด: **http(s)** + **HLS** (hls.js) เล่นพร้อมกัน, RTSP แตะเปิด worker preview; `file`/`browser`; ingest `/app/cameras/ingest/:feedId`
│   │   │   ├── pipelines/            #   Pipeline management + start/stop (ROI polygon + cascade smart crop in dialog)
│   │   │   ├── events/               #   Event history + `q` / optional `camera_id` + date query from Playback + Excel/PDF export
│   │   │   ├── users/                #   User management + face enroll dialog + face-enrollment page
│   │   │   ├── face-monitor/         #   Pipeline WS via `app-media-player` + face event log (UI chrome aligned with Live)
│   │   │   ├── live-stream/          #   `/app/live/:pipelineId` — `app-media-player` WS + route snapshot id + browser offscreen ingest
│   │   │   ├── algorithms/           #   AI Algorithm Store (marketplace)
│   │   │   ├── settings/             #   Notifications, AI thresholds, API Keys, Enterprise/RBAC tab
│   │   │   ├── video-wall/           #   Layout 1×1 / 2×2 / 3×3 + `WallSlotPlayerComponent` (ที่ `/app/command-center/wall`)
│   │   │   ├── playback/             #   `GET /cameras/.../recordings`, `resolveApiMediaUrl`, i18n `PLAYBACK.*`, paginator, link to `/app/events`
│   │   │   └── ai-studio/            #   AI Studio (Playground image+video, Datasets, Training)
│   ├── .postcssrc.json               # PostCSS config for TailwindCSS v4
│   ├── Dockerfile                    # Angular build + Nginx serve
│   └── nginx.conf                    # SPA routing + API/WS proxy
│   │   ├── app.routes.ts             #   Routing with lazy loading + guards
│   │   └── app.config.ts             #   Providers (Zoneless, HTTP, ECharts, Toastr, i18n)
│   ├── src/tailwind.css              # TailwindCSS v4 import (separate from SCSS)
│   ├── src/environments/             # API URL config (fileReplacements for prod)
│   └── src/assets/i18n/              # Translation files (en.json, th.json)
│
├── backend/
│   ├── app/                          # FastAPI application
│   │   ├── main.py                   # App entry point + lifespan
│   │   ├── core/                     # Config, security, dependencies, exceptions
│   │   ├── db/                       # SQLAlchemy engine & base classes
│   │   ├── models/                   # ORM models (tenant, vision, events, ai_studio, api_keys, …)
│   │   ├── schemas/                  # Pydantic v2 request/response schemas (incl. audit_log_schema, api_key_schema)
│   │   ├── services/                 # Business logic (20+ modules incl. embedding, api_key, audit, health)
│   │   ├── api/v1/endpoints/         # REST & WebSocket (15 routers incl. algorithms, ai_studio, api_keys, dashboard)
│   │   └── utils/                    # Image processing helpers
│   ├── worker/                       # AI Workers (GPU inference + training)
│   │   ├── main.py                   # Inference queue consumer + pipeline manager
│   │   ├── training_worker.py        # Training queue consumer (YOLO fine-tuning)
│   │   ├── pipeline_runner.py        # RTSP capture + inference + face matching hooks
│   │   ├── face_matcher.py           #   pgvector user match (psycopg2)
│   │   ├── config.py                 # Worker-specific settings
│   │   ├── utils.py                  # Frame encoding, `draw_bounding_boxes` (scaled text + outline, label above/below)
│   │   └── models/                   # AI model wrappers
│   │       ├── yolo_detector.py      #   YOLO (ultralytics)
│   │       └── face_recognizer.py    #   InsightFace
│   ├── alembic/                      # Database migrations
│   ├── scripts/                      # Utility scripts
│   │   ├── seed.py                   #   Interactive superadmin creation
│   │   ├── seed_mockup.py            #   Full mockup data (all tables linked)
│   │   └── seed_algorithms.py        #   119 algorithm definitions
│   ├── tests/                        # Pytest test suite (**180** tests; รวม `test_model_files` / `test_ai_models_tenant` / recordings `source` / `event_label_mode`+`event_labels` / ROI / smart crop / pipeline health / settings test-notification / cameras list `{items,total}` ฯลฯ)
│   ├── Dockerfile                    # API image (python:3.12-slim)
│   ├── Dockerfile.worker             # Worker GPU image (nvidia/cuda:12.8.1 + PyTorch nightly cu128)
│   ├── Dockerfile.worker.cpu         # Worker CPU image (python:3.12-slim, no CUDA)
│   ├── requirements.txt              # API dependencies
│   ├── requirements.worker.txt       # Worker local dependencies (torch, ultralytics, GPU)
│   ├── requirements.worker.gpu.txt   # Worker Docker GPU deps (torch installed separately)
│   ├── requirements.worker.docker.txt # Worker Docker CPU deps (onnxruntime CPU)
│   ├── .python-version               # Python 3.12 (pyenv/uv) — matches Dockerfiles + CI
│   └── docker-compose.yml            # Backend-only dev stack (api+worker+pg+pgbouncer+redis) — see "Compose files" below
│
├── docker-compose.yml                # Full-stack with GPU worker + healthchecks + env var secrets
├── docker-compose.dev.yml            # Override: mount backend/tests + alembic into the api container
├── docker-compose.worker-cpu.yml     # Override: worker + training-worker CPU mode (no GPU needed)
├── docker-compose.https.yml          # Override: LAN HTTPS via mkcert certs (browser getUserMedia)
├── docker-compose.external-db.yml    # Override: use a managed/external PostgreSQL
├── .env.example                      # Environment variables template for production
├── .pre-commit-config.yaml           # Local hooks: ruff, prettier, gitleaks, large-file/private-key checks
├── .github/workflows/ci.yml          # CI pipeline (lint, test, build)
├── .github/CODEOWNERS                # Review ownership
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md
├── scripts/backup.sh                 # Database + media volume backup
├── scripts/restore.sh                # Restore from backup
```

> **Archived code:** the pre-platform `legacy/` tree (old `ivap-project` + `ivap-ai-service`) and the
> `cityguard/` static demo were removed from the active branches on 2026-11-07. They are frozen on the
> [`archive/legacy-2026`](https://github.com/chanachaipmgeng/IVAP_CLOUD_PLATFORM/tree/archive/legacy-2026)
> branch (see its `ARCHIVE.md`).

### Compose files — which one to use

| File | Run from | Use when |
|------|----------|----------|
| `docker-compose.yml` (+ overrides above) | repo root | **Default.** Full stack incl. frontend, monitoring, `db-init` (migrations + seed), the non-superuser `ivap_app` DB role that makes Row-Level Security effective, and optional profiles (`triton`, `media-s3`, …). |
| `backend/docker-compose.yml` | `backend/` | Backend-only inner loop (API + GPU worker + Postgres/PgBouncer/Redis, source bind-mounted). No frontend, no monitoring, no `db-init`, and it connects as the Postgres **superuser** (`POSTGRES_USER`) rather than the `ivap_app` runtime role, so RLS is bypassed — fine for quick API/worker iteration, **not** for tenant-isolation testing. |

Everything in the Quick Start sections below uses the root compose file.

## Quick Start (Docker - Recommended)

### Prerequisites

- Docker & Docker Compose
- **GPU mode (default):** NVIDIA Driver >= 570 + [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
- **CPU mode:** No GPU required

### 1. Start Everything (GPU)

```bash
# Build all images (worker builds CUDA 12.8 + PyTorch nightly — first build ~15 min)
docker compose build

# Start PostgreSQL + Redis first
docker compose up -d postgres redis

# Run migrations + seed mockup data (one-time)
docker compose --profile init run --rm db-init

# Start all services (frontend + api + worker with GPU)
docker compose up -d
```

### 1b. Start Everything (CPU — no GPU)

```bash
docker compose build
docker compose up -d postgres redis
docker compose --profile init run --rm db-init
docker compose -f docker-compose.yml -f docker-compose.worker-cpu.yml up -d
```

### Verify GPU in Worker

```bash
docker compose exec worker nvidia-smi
```

### 2. Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:4200 |
| API Docs | http://localhost:8000/docs |

### 3. Login Credentials (Mockup Data)

| Role | Email | Password |
|------|-------|----------|
| Superadmin | admin@ivap.io | password123 |
| Company Admin | admin@acmemfg.com | password123 |
| Company Admin | admin@visionsec.com | password123 |
| User | user1@acmemfg.com | password123 |

## Quick Start (Manual Development)

### Prerequisites

- Node.js 20.x and npm ≥ 10 (`frontend/.nvmrc`; `engines` in `frontend/package.json` — Node 21+ is not supported by the pinned toolchain)
- Python 3.12 (`backend/.python-version`)
- Docker (for PostgreSQL + Redis only)

### 1. Start Database + Redis

```bash
docker compose up -d postgres redis
```

### 2. Setup Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # Linux/Mac

pip install -r requirements.txt
cp .env.example .env
# Edit .env: change postgres/redis hostnames to localhost

alembic upgrade head
python -m scripts.seed_mockup
python -m scripts.seed_algorithms
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Setup Frontend

```bash
cd frontend
npm install
ng serve
```

`ng serve` uses **`frontend/proxy.conf.json`**: proxies **`/api`** (REST + **WebSocket** `/api/v1/ws`), **`/snapshots`**, **`/clips`**, and **`/playground`** to `http://localhost:8000`. Dev **`environment.ts`** uses **`apiUrl: '/api/v1'`** and a dynamic **`wsUrl`** on the same origin as the dev server.

### 4. Run Tests

```bash
cd backend
pytest -v
```

## Frontend Routes

| Path                          | Guard              | Component                |
|-------------------------------|---------------------|--------------------------|
| `/login`                      | None               | Login page               |
| `/superadmin/companies`       | auth + superadmin  | Company management (+ **Manage members** → `/app/users?company_id=` via `Router.navigate`) |
| `/superadmin/users`          | auth + superadmin  | All platform users (`GET /superadmin/users`, filters, link to tenant `/app/users`) |
| `/superadmin/models`          | auth + superadmin  | Global AI models         |
| `/superadmin/logs`            | auth + superadmin  | System Health            |
| `/superadmin/audit-logs`    | auth + superadmin  | Audit logs (table + filters) |
| `/superadmin/feature-flags` | auth + superadmin  | Feature flags toggles    |
| `/app/dashboard`              | auth + tenant      | Dashboard (face events 24h; ECharts via **`ChartThemeService`**) |
| `/app/analytics`              | auth + tenant      | Advanced Analytics + Excel/PDF export |
| `/app/playback`               | auth + tenant      | Playback — `GET /cameras/{id}/recordings` (`RecordingListResponse`), local-day `start_date`/`end_date`, paginator, **`resolveApiMediaUrl`** for clips, i18n `PLAYBACK.*`, links to `/app/events` + download |
| `/app/video-wall`             | auth + tenant      | Multi-pipeline wall (layout + slots) + events sidebar; browser ingest ฝังในช่อง |
| `/app/locations`              | auth + tenant      | Location list            |
| `/app/cameras`                | auth + tenant      | Camera list (search / protocol / status); **grid** = พรีวิวหลายการ์ด (http/HLS ในเบราว์เซอร์, RTSP ผ่าน worker เมื่อแตะ) |
| `/app/cameras/ingest/:feedId` | auth + tenant      | Browser camera JPEG → WS ingest |
| `/app/pipelines`              | auth + tenant      | Pipeline list            |
| `/app/algorithms`             | auth + tenant      | AI Algorithm Store       |
| `/app/events`                 | auth + tenant      | Event history (All / Face + filters + **`q`**); optional URL query **`camera_id`**, **`start_date`**, **`end_date`** (from Playback) |
| `/app/users`                  | auth + tenant      | User management (superadmin needs `?company_id=`) |
| `/app/users/:id/face`         | auth + tenant      | Face enrollment (page; superadmin: add `?company_id=`) |
| `/app/face-monitor`           | auth + tenant      | Face monitor (stream+log)|
| `/app/ai-studio/playground`   | auth + tenant      | Model Playground (image, video, webcam, or tenant camera preview; API queues inference to **GPU worker**; shared **`playground`** volume) |
| `/app/ai-studio/datasets`     | auth + tenant      | Dataset Manager          |
| `/app/ai-studio/datasets/:id` | auth + tenant      | Dataset detail, snapshots, and restore after confirmation |
| `/app/ai-studio/training`     | auth + tenant      | Training Center          |
| `/app/ai-studio/compare`      | auth + tenant      | Compare two YOLO models from each model's latest completed evaluation |
| `/app/ai-models`              | auth + tenant      | Company models, including core compare of two versions of one model key |
| `/app/settings`               | auth + tenant      | Company settings + API Keys tab |
| `/app/live/:pipelineId`       | auth + tenant      | Live video stream        |

## API Endpoints

### Authentication

| Method | Endpoint                 | Access     | Description              |
|--------|--------------------------|------------|--------------------------|
| POST   | `/api/v1/auth/login`     | Public     | Login, returns JWT       |
| POST   | `/api/v1/auth/register`  | Superadmin | Register new user        |
| GET    | `/api/v1/auth/me`        | Any auth   | Current user info        |

### Superadmin (Platform Management)

| Method | Endpoint                           | Description              |
|--------|------------------------------------|--------------------------|
| GET    | `/api/v1/superadmin/companies`     | List all companies       |
| POST   | `/api/v1/superadmin/companies`     | Create company           |
| GET    | `/api/v1/superadmin/companies/{id}`| Company detail           |
| PUT    | `/api/v1/superadmin/companies/{id}`| Update company           |
| GET    | `/api/v1/superadmin/users`         | List all users (optional `company_id`, `role`, `q`, pagination); includes `company_name` |
| POST   | `/api/v1/superadmin/models`        | สร้างโมเดล: `company_id` optional; ไม่ส่ง/ว่าง = หลายแถว (ทุก company) → **201 + array**; แนวทาง `file_path` normalize `/models/…` → `/app/models_store/…` |
| GET    | `/api/v1/superadmin/models`        | List global AI models (กรอง `model_files` คล้าย `GET /ai-models`) |
| PUT    | `/api/v1/superadmin/models/{id}`   | Update AI model          |
| GET    | `/api/v1/superadmin/feature-flags` | View all feature flags   |
| PUT    | `/api/v1/superadmin/feature-flags/{name}` | Toggle feature flag |
| GET    | `/api/v1/superadmin/audit-logs`    | View user action audit trail |

### Users

| Method | Endpoint                    | Access        | Description          |
|--------|-----------------------------|---------------|----------------------|
| POST   | `/api/v1/users`             | Admin+        | **Create user** (company_admin assigns to own company) |
| GET    | `/api/v1/users`             | Admin+        | List users (**superadmin** must pass **`company_id`** query) |
| GET    | `/api/v1/users/{id}`        | Any auth      | User detail          |
| PUT    | `/api/v1/users/{id}`        | Admin+        | Update user          |
| DELETE | `/api/v1/users/{id}`        | Admin+        | Soft delete          |
| POST   | `/api/v1/users/{id}/face`   | Admin+        | Upload face image (enroll) |
| POST   | `/api/v1/users/{id}/face/enroll` | Admin+   | Same as `/face` (alias) |
| DELETE | `/api/v1/users/{id}/face`   | Admin+        | Clear `face_embedding` (un-enroll) |

User list/detail responses include **`has_face_enrolled`** (boolean).

**Company AI models:** `GET /api/v1/ai-models` — if the company has no face-type model yet, the API may auto-create a default **InsightFace** row on first list (see `camera_service.list_ai_models`).

### API Keys

| Method | Endpoint                    | Access        | Description              |
|--------|-----------------------------|---------------|--------------------------|
| POST   | `/api/v1/api-keys`          | Admin+        | Create key (raw key shown once) |
| GET    | `/api/v1/api-keys`          | Admin+        | List active keys         |
| DELETE | `/api/v1/api-keys/{id}`     | Admin+        | Revoke key               |

### Dashboard Analytics

| Method | Endpoint                           | Access     | Description              |
|--------|------------------------------------|------------|--------------------------|
| GET    | `/api/v1/dashboard/summary`        | Any auth   | Total events, pending, cameras, pipelines |
| GET    | `/api/v1/dashboard/events-by-day`  | Any auth   | Event count per day      |
| GET    | `/api/v1/dashboard/events-by-type` | Any auth   | Breakdown by event type  |
| GET    | `/api/v1/dashboard/events-by-status`| Any auth  | Breakdown by status      |

### Locations, Cameras, Pipelines, Events, Settings

Full CRUD endpoints -- see `http://localhost:8000/docs` for interactive API docs.

**Camera preview (no pipeline, worker path):** `POST /api/v1/cameras/preview/start` → WebSocket `/api/v1/ws/camera-preview/{session_id}?token=...` → `POST /api/v1/cameras/preview/{session_id}/stop` returns `{ "stopped": true, "preview_session_id": "..." }`. Requires inference **worker** running; stream URL must be reachable **from the worker**. **สตรีม http(s) / HLS บนการ์ดรายการกล้อง** — UI ใช้ **`app-media-player` html5** + **hls.js** โดยไม่เรียก endpoint นี้ (เล่นในเบราว์เซอร์; ต้อง CORS จากโดเมนสตรีม). See `docs/กล้อง-พรีวิวและ-URL-สตรีม.md` (Thai).

**Playback clips:** `GET /api/v1/cameras/{camera_id}/recordings` returns **`RecordingListResponse`** (`items`, `total`). ข้อมูลดึงจากตาราง **`video_recordings`** (Enterprise Recording) ด้วย SQL LIMIT/OFFSET. Query: required **`date`** (YYYY-MM-DD); optional paired **`start_date`** / **`end_date`** (ISO 8601) to align **event** clips with the browser calendar day; **`skip`**, **`limit`** (1–500). Each **`RecordingChunk`** may include **`event_id`**, **`event_type`**, **`created_at`**.

**Events list:** `GET /api/v1/events` supports optional **`camera_id`** (UUID), **`q`** (keyword on `event_type` + **`payload_text`**), and date range filters. **`GET /api/v1/events/faces`** — same filters including **`camera_id`** and **`q`** (face events only).

### AI Studio

| Method | Endpoint                                  | Access     | Description                   |
|--------|-------------------------------------------|------------|-------------------------------|
| POST   | `/api/v1/ai-studio/playground/image`      | Any auth   | Queue image to **inference worker** (`ai_vision:playground_queue`); API polls Redis `ai_vision:playground_result:{id}` (timeout **`PLAYGROUND_JOB_TIMEOUT_SEC`**). `source_kind` accepts `image`, `webcam`, or `camera` |
| POST   | `/api/v1/ai-studio/playground/video`     | Any auth   | Decode first video frame on API, then same worker queue as `/playground/image` |
| GET    | `/api/v1/ai-studio/models/compare`        | `ai_studio:read` | Latest completed evaluation for two tenant models (`left_id`, `right_id`); missing evaluation is `null` |
| POST   | `/api/v1/ai-models/{id}/evaluate`         | `models:write` | Queue evaluation on a dataset; optional `dataset_version_id` reads that snapshot |
| GET    | `/api/v1/ai-models/{id}/evaluations`      | `models:read` | Evaluation history, including `metrics`, `per_class`, and `class_names` |
| POST   | `/api/v1/ai-models/{id}/versions/compare` | `models:read` | Compare the newest candidate version with the active version of the same core model key; `available=false` when core is off or fewer than two versions exist |
| POST   | `/api/v1/ai-studio/datasets`              | Admin+     | Create dataset                |
| GET    | `/api/v1/ai-studio/datasets`              | Any auth   | List datasets                 |
| GET    | `/api/v1/ai-studio/datasets/{id}`         | Any auth   | Dataset detail + images       |
| GET    | `/api/v1/ai-studio/datasets/{id}/versions` | `ai_studio:read` | List immutable dataset snapshots |
| POST   | `/api/v1/ai-studio/datasets/{id}/versions` | `ai_studio:write` | Snapshot the working copy |
| POST   | `/api/v1/ai-studio/datasets/{id}/versions/{version_id}/restore` | `ai_studio:write` | Snapshot the current working copy as `pre_restore`, then restore that version and reindex the gallery |
| POST   | `/api/v1/ai-studio/datasets/{id}/images`  | Admin+     | Upload images to dataset      |
| DELETE | `/api/v1/ai-studio/datasets/{id}`         | Admin+     | Delete dataset                |
| POST   | `/api/v1/ai-studio/train`                 | Admin+     | Create training job           |
| GET    | `/api/v1/ai-studio/train`                 | Any auth   | List training jobs            |
| GET    | `/api/v1/ai-studio/train/{id}`            | Any auth   | Training job status + progress|
| POST   | `/api/v1/ai-studio/train/{id}/cancel`     | Admin+     | Cancel training job           |

### WebSocket

| Protocol | Endpoint                             | Description                   |
|----------|--------------------------------------|-------------------------------|
| WS       | `/api/v1/ws/stream/{pipeline_id}`    | Live video stream (frames)    |
| WS       | `/api/v1/ws/camera-preview/{session_id}` | Camera preview JPEG stream (no pipeline) — after `POST /cameras/preview/start` |
| WS       | `/api/v1/ws/browser-ingest/{feed_id}` | Upload JPEG frames from browser (camera `protocol=browser`; JWT + Redis meta) |
| WS       | `/api/v1/ws/events`                  | Real-time event notifications |

### Health & metrics

| Method | Endpoint            | Description                          |
|--------|---------------------|--------------------------------------|
| GET    | `/health`           | Simple liveness                      |
| GET    | `/health/detailed`  | DB + Redis + GPU checks              |
| GET    | `/metrics`          | Prometheus scrape (instrumentator)   |

## Core Features

- **Multi-Tenant Architecture** -- Data isolation via `company_id` + Row-Level filtering
- **Dynamic AI Pipeline** -- Pair any camera + AI model with custom JSONB configuration
- **Face Recognition** -- pgvector `Vector(512)` for InsightFace embeddings; API enrollment; worker **`face_matcher`** matches live frames to enrolled users (`ai_config.face_threshold`, default `0.6` similarity)
- **RBAC & Security** -- Permission-based RBAC (`ENABLE_RBAC_AUTH`), custom tenant roles, JWT + rate limiting (slowapi); legacy 3-tier roles remain for JWT/superadmin
- **Real-time Streaming** -- WebSocket JPEG (pipeline / camera preview) + Redis Pub/Sub + auto-reconnect; **HLS / progressive** ในเบราว์เซอร์ผ่าน **hls.js** + `Html5VideoSurface` (การ์ดกล้อง, Playback, ฯลฯ)
- **Scalable GPU Workers** -- Scale AI workers via `docker compose up --scale worker=N` with Heartbeat monitoring
- **Notification System** -- LINE Notify + Webhook + Telegram + Discord alerts, auto-triggered by `event_consumer.py` background task
- **Data Retention** -- Automated background cleanup of old events and media files (>30 days)
- **Event Pipeline** -- Worker publishes to Redis -> `event_consumer` persists to DB + sends notifications automatically
- **Event Status Workflow** -- Events track pending/handled/dismissed status with `handled_by` and `handled_at`
- **Alarm Picture Wall** -- Dashboard grid showing latest detection snapshots with confidence bars; Angular resolves relative **`/snapshots/`** URLs via **`resolveApiMediaUrl()`** (`frontend/src/app/core/utils/api-media-url.ts`) + dev **`proxy.conf.json`** so images do not hit the SPA origin by mistake
- **Pop-up + Sound Alerts** -- Real-time toastr popups + audio alerts on AI detection via WebSocket
- **Alarm Badge** -- Pending alarm count badge on Events nav item, live-updated via WebSocket
- **Live Stream Screenshot** -- Capture button downloads current frame as PNG from live stream
- **Multi-Protocol Cameras** -- Support RTSP, RTMP, HTTP, GB28181 protocols via `stream_url` + `protocol` field
- **Batch Camera Import** -- CSV upload to create multiple cameras at once via `POST /cameras/batch`
- **Video Clip Recording** -- Worker records pre/post-event MP4 clips (configurable `clip_pre_seconds`/`clip_post_seconds`) via `FrameRingBuffer`
- **Audit Log** -- Tracks user actions with `audit_logs` table; superadmin can query via `/superadmin/audit-logs`
- **Dashboard Analytics** -- `/dashboard/summary`, events-by-day/type/status aggregate endpoints for charts; **shared ECharts styling** via `ChartThemeService` (same tokens as Analytics)
- **Advanced Analytics** -- Dedicated `/app/analytics` page with custom date ranges, multi-filter support (pipeline/camera), and detailed trend/distribution charts (Top-N, Hourly Peak) via ECharts. Includes **Spatial Analytics** with Heatmap grids and Dwell Time clustering analysis.
- **Pipeline Scheduling** -- Time-based AI activation (days, start/end time) to reduce false alerts during business/off hours; validated via `schedule_config`
- **Playback** -- Calendar + camera list; lists **filesystem** chunks under `{clips}/{camera_id}/{date}/` plus **event** clips (`/clips/...`) in the selected time window; **`resolveApiMediaUrl`** for `<video>`; **seek** + ±5s/±10s; paginator; deep-link to **Events** with query params
- **Resource Check** -- Pipeline start verifies resource availability before enqueuing to worker
- **Algorithm Storehouse** -- 119 built-in AI algorithms in 12 categories with Redis caching
- **Model Versioning & Rollback** -- `AIModel` file replacements are version-controlled, allowing users to rollback to previous weights (`POST /ai-models/{id}/rollback`) via the UI history panel.
- **Multi-Model Cascading** -- Pipeline supports N algorithms per camera with conditional execution and interval-based skipping
- **Frame Skipping Optimization** -- Separate `target_fps` (streaming) and `ai_fps` (inference) to reduce GPU load
- **Zoneless + Signals** -- Angular 21 zoneless change detection with reactive Signals across feature + shared components
- **TailwindCSS v4** -- PostCSS-based with `.postcssrc.json`, separate CSS import for Angular compatibility
- **Cyber Dark UI** -- SOC-style dark theme with glow effects, scanline grid, animated indicators, Skeleton Loaders, Route Animations
- **Internationalization** -- Thai and English via ngx-translate
- **Webcam Capture** -- Face enrollment via webcam or file upload with InsightFace vector extraction
- **Data Export** -- Excel (xlsx) and PDF (jsPDF) reports for events, users, and analytics
- **Dashboard Charts** -- ECharts bar/pie charts + per-camera online/offline status grid
- **CRUD Dialogs** -- MatDialog forms for all entities (companies, locations, cameras, pipelines, users)
- **Face Embedding** -- Auto-extracts 512-dim InsightFace vector via `embedding_service.py`
- **Infrastructure Monitoring** -- Prometheus metrics endpoint + Grafana dashboard integrated in Docker Compose
- **AI Studio: Model Playground** -- Upload image/video (or webcam frame); **inference runs on inference worker** (Redis queue + shared `playground` volume with API)
- **AI Studio: Dataset Manager** -- Create datasets, upload training images with multi-file support
- **AI Studio: Training Center** -- Launch YOLO fine-tuning jobs with progress tracking, cancel support, and auto-deployment of trained models
- **Event clip files** -- Worker writes pre/post-buffer MP4s for detections (`clip_pre_seconds` / `clip_post_seconds`); paths stored on **`events.clip_url`**; listed on **Playback** together with any manual/VOD files under the per-day folder

## UI Design System (M3 + hybrid brand motion)

Tenant/superadmin chrome uses **Angular Material 3** inside **`.ivap-app-shell`** (opaque `--mat-sys-*` surfaces). **Landing** and **auth** use **`ivap-m3-native`** panels. Decorative motion (KPI glow, aurora orbs, scan lines) is gated by **`html.ivap-brand-motion`** — see [`docs/frontend-ui-chrome.md`](docs/frontend-ui-chrome.md).

| Element             | Pattern                                                    |
|---------------------|------------------------------------------------------------|
| Section shells      | **`.ivap-panel`** — one per block; no stacked glass/cyber borders |
| Toolbars            | **`.ivap-filter-toolbar`** / **`.ivap-page-toolbar`** (40px) |
| Primary actions     | **`mat-flat-button color="primary"`** (no gradient CTAs in app shell) |
| Secondary actions   | **`mat-stroked-button`**; icon-only → **`mat-icon-button`** |
| Tables              | `mat-table` in `.ivap-panel`; **`hover-row`**; M3 header typography |
| Form fields         | **`mat-form-field ivapField="toolbar"`** / **`ivapField="form"`** |
| Dialogs / toasts    | **`APP_M3_DIALOG_DEFAULTS`**, **`APP_M3_SNACKBAR_DEFAULTS`**, **`APP_M3_TOASTR_DEFAULTS`** |
| Theme               | Dark default + light via `ThemeService` → `data-theme='light'` |
| Brand accent        | **`brand-mark`** gradient logo tiles; semantic tokens `--accent-cyan` / `--accent-purple` |
| Live stream         | `app-media-player` WS canvas + client bbox overlay; stream stage tokens |
| CRUD dialogs        | MatDialog + `ivap-m3-native` host; confirm via **`ConfirmDialogComponent`** |

Color accents by context: cyan (general), purple (admin/AI), green (active/success), orange (warnings), red (errors/stop).

## Database Schema

15 tables with UUID primary keys and tenant isolation via `company_id`. After migrations 008–010 the `events` table is **partitioned by `RANGE (created_at)` monthly**, has a **GIN index** on `payload jsonb_path_ops`, and is mirrored into a **`events_heatmap_daily` MATERIALIZED VIEW** refreshed every 5 min.

| Table              | Description                                    |
|--------------------|------------------------------------------------|
| `companies`        | Tenant organizations                           |
| `locations`        | Physical sites per company                     |
| `users`            | Users with role and optional face embedding    |
| `cameras`          | RTSP camera sources per location               |
| `ai_models`        | AI model registry (YOLO, InsightFace, etc.)    |
| `pipelines`        | Camera + AI Model pairings with JSONB config   |
| `events`           | Detection events with payload and snapshots    |
| `company_settings` | Notification and AI default configurations     |
| `algorithm_definitions` | 119 built-in AI algorithms in 12 categories |
| `api_keys`         | Company-scoped API keys for integrations       |
| `datasets`         | Training datasets per company (AI Studio)      |
| `dataset_images`   | Individual images within datasets              |
| `training_jobs`    | Model training jobs with progress + metrics    |
| `audit_logs`       | User action audit trail (action, resource, detail) |
| `video_recordings` | Enterprise Recording index for Playback (P3)   |

## Environment Variables

| Variable                       | Description                     | Default                    |
|--------------------------------|---------------------------------|----------------------------|
| `DATABASE_URL`                 | PostgreSQL connection string (ผ่าน PgBouncer) | Required (default `postgresql+asyncpg://...@pgbouncer:5432/...`) |
| `REDIS_URL`                    | Redis connection string         | `redis://localhost:6379/0` |
| `SECRET_KEY`                   | JWT signing key                 | Required                   |
| `ALGORITHM`                    | JWT algorithm                   | `HS256`                    |
| `ACCESS_TOKEN_EXPIRE_MINUTES`  | Token expiry in minutes         | `30`                       |
| `CORS_ORIGINS`                 | Allowed CORS origins (JSON)     | `["http://localhost:4200","http://localhost:4201"]` |
| `DEBUG`                        | Enable debug mode               | `false`                    |
| `WORKER_CONCURRENCY`           | Max concurrent pipelines        | `4`                        |
| `WORKER_DEVICE`                | Inference device                | `cuda:0` (Docker GPU), `cpu` |
| `DEFAULT_CONFIDENCE_THRESHOLD` | AI detection threshold          | `0.5`                      |
| `SPATIAL_HEATMAP_CACHE_TTL_SECONDS` | Redis cache TTL สำหรับ spatial heatmap / dwell-time | `60` |
| `ENABLE_HW_DECODE`             | PyAV + NVDEC สำหรับ RTSP        | `1` (GPU compose; `0` on worker-cpu) |
| `ENABLE_MEDIAMTX_PUBLISH`      | Worker push annotated stream ผ่าน ffmpeg → MediaMTX | `0` (off) |
| `INFERENCE_BACKEND`            | `local` / `triton` (gRPC)      | `local`                    |
| `ENABLE_KAFKA_BROKER`          | เปิด Kafka producer/consumer (mirror events) | `0` (off) |
| `KAFKA_BOOTSTRAP_SERVERS`      | host:port ของ Kafka cluster    | `kafka:9092`               |
| `ENABLE_CLICKHOUSE_ANALYTICS`  | route heatmap range > 7 วันไป ClickHouse | `0` (off) |
| `ENABLE_EVENTS_PARTITION_MAINTENANCE` | Auto-create monthly partition | `1` (on) |
| `ENABLE_HEATMAP_MV_REFRESH`    | Refresh MV `events_heatmap_daily` periodic | `1` (on) |

## Contributing & security

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — dev setup, branch naming, Conventional Commits, PR checklist, how to run backend `pytest`/`ruff` and frontend lint/Vitest/Playwright.
- [`SECURITY.md`](SECURITY.md) — how to report a vulnerability (private, not via public issues).
- [`CHANGELOG.md`](CHANGELOG.md) — Keep a Changelog; add an **Unreleased** entry for user-visible changes.
- [`.github/CODEOWNERS`](.github/CODEOWNERS) — review ownership; [`.pre-commit-config.yaml`](.pre-commit-config.yaml) — optional local hooks (`pip install pre-commit && pre-commit install`).

## License

Proprietary -- Copyright (c) 2026 chanachaipmgeng / IVAP. All rights reserved. See [`LICENSE`](LICENSE). Third-party components keep their own licenses — notably Ultralytics YOLO is AGPL-3.0, which carries source-disclosure obligations for network use unless an Ultralytics Enterprise License is held.
