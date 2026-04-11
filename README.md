# IVAP_CLOUD_PLATFORM

**Intelligent Video Analytics Platform** -- แพลตฟอร์มวิเคราะห์ภาพวิดีโอจากกล้องวงจรปิดอัจฉริยะแบบ Multi-Tenant SaaS

## Overview

ระบบ AI Camera Vision ที่รองรับลูกค้าหลายบริษัทในระบบเดียว (Multi-Tenant) สามารถจับคู่กล้อง RTSP กับโมเดล AI ได้อย่างยืดหยุ่น พร้อมขยายสเกลผ่าน Docker containers รองรับ GPU acceleration สำหรับ AI inference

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
| UI Theme    | Cyber Dark (SOC-style) with cyan/purple accents|
| Charts      | ECharts (ngx-echarts)                          |
| Video       | HLS.js + WebSocket binary stream               |
| Export      | xlsx (Excel) + jsPDF (PDF reports)             |
| Webcam      | ngx-webcam (face enrollment capture)           |
| i18n        | ngx-translate (Thai / English)                 |
| Toast       | ngx-toastr (notifications)                     |
| Backend     | FastAPI (Python 3.12, fully async)              |
| Database    | PostgreSQL 16 + pgvector                       |
| Cache/Queue | Redis 7 (Pub/Sub + Task Queue)                 |
| AI Runtime  | PyTorch nightly (CUDA 12.8), OpenCV, Ultralytics YOLO, InsightFace |
| GPU         | NVIDIA CUDA 12.8 + cuDNN (nvidia/cuda base image)                 |
| Auth        | JWT (python-jose) + bcrypt                     |
| ORM         | SQLAlchemy 2.0 (Async + asyncpg)               |
| Migration   | Alembic (Async)                                |
| Deploy      | Docker Compose + NVIDIA Container Toolkit (GPU worker)             |

## Project Structure

```
IVAP_CLOUD_PLATFORM/
├── frontend/                         # Angular 21 application (Zoneless + Signals)
│   ├── src/app/
│   │   ├── core/                     # Shared core module
│   │   │   ├── models/               #   TypeScript interfaces (6 model files)
│   │   │   ├── services/             #   API services (13: API + export + websocket + algorithm)
│   │   │   ├── guards/               #   Route guards (auth, superadmin, tenant)
│   │   │   └── interceptors/         #   HTTP interceptor (JWT Bearer)
│   │   ├── layouts/                  # Page layouts (Cyber Dark theme)
│   │   │   ├── superadmin-layout/    #   SOC-style dark with purple accents
│   │   │   └── tenant-layout/        #   Dark with cyan accents + signal-based alerts
│   │   ├── features/                 # Feature modules (lazy-loaded, all use Signals)
│   │   │   ├── login/                #   Login page
│   │   │   ├── dashboard/            #   Command center with ECharts
│   │   │   ├── superadmin/           #   Company management, AI models, logs
│   │   │   ├── locations/            #   Location management
│   │   │   ├── cameras/              #   Camera management
│   │   │   ├── pipelines/            #   Pipeline management + start/stop
│   │   │   ├── events/               #   Event history + Excel/PDF export
│   │   │   ├── users/                #   User management + webcam face enrollment
│   │   │   ├── algorithms/           #   AI Algorithm Store (marketplace)
│   │   │   ├── settings/             #   Notification + AI config
│   │   │   └── live-stream/          #   HLS + WebSocket dual-mode stream viewer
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
│   │   ├── models/                   # ORM models (9 tables incl. algorithm_definitions)
│   │   ├── schemas/                  # Pydantic v2 request/response schemas
│   │   ├── services/                 # Business logic layer (12 services)
│   │   ├── api/v1/endpoints/         # REST & WebSocket endpoints (10 routers)
│   │   └── utils/                    # Image processing helpers
│   ├── worker/                       # AI Worker (GPU inference)
│   │   ├── main.py                   # Queue consumer + pipeline manager
│   │   ├── pipeline_runner.py        # RTSP capture + inference loop
│   │   ├── config.py                 # Worker-specific settings
│   │   ├── utils.py                  # Frame encoding, bounding box
│   │   └── models/                   # AI model wrappers
│   │       ├── yolo_detector.py      #   YOLO (ultralytics)
│   │       └── face_recognizer.py    #   InsightFace
│   ├── alembic/                      # Database migrations
│   ├── scripts/                      # Utility scripts
│   │   ├── seed.py                   #   Interactive superadmin creation
│   │   ├── seed_mockup.py            #   Full mockup data (all tables linked)
│   │   └── seed_algorithms.py        #   103 algorithm definitions
│   ├── tests/                        # Pytest test suite (8 test files)
│   ├── Dockerfile                    # API image (python:3.12-slim)
│   ├── Dockerfile.worker             # Worker GPU image (nvidia/cuda:12.8.1 + PyTorch nightly cu128)
│   ├── Dockerfile.worker.cpu         # Worker CPU image (python:3.12-slim, no CUDA)
│   ├── requirements.txt              # API dependencies
│   ├── requirements.worker.txt       # Worker local dependencies (torch, ultralytics, GPU)
│   ├── requirements.worker.gpu.txt   # Worker Docker GPU deps (torch installed separately)
│   └── requirements.worker.docker.txt # Worker Docker CPU deps (onnxruntime CPU)
│
├── docker-compose.yml                # Full-stack with GPU worker (requires NVIDIA driver)
├── docker-compose.worker-cpu.yml     # Override: worker CPU mode (no GPU needed)
```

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

- Node.js 20+ and npm
- Python 3.12+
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

### 4. Run Tests

```bash
cd backend
pytest -v
```

## Frontend Routes

| Path                          | Guard              | Component                |
|-------------------------------|---------------------|--------------------------|
| `/login`                      | None               | Login page               |
| `/superadmin/companies`       | auth + superadmin  | Company management       |
| `/superadmin/models`          | auth + superadmin  | Global AI models         |
| `/superadmin/logs`            | auth + superadmin  | System logs              |
| `/app/dashboard`              | auth + tenant      | Dashboard                |
| `/app/locations`              | auth + tenant      | Location list            |
| `/app/cameras`                | auth + tenant      | Camera list              |
| `/app/pipelines`              | auth + tenant      | Pipeline list            |
| `/app/algorithms`             | auth + tenant      | AI Algorithm Store       |
| `/app/events`                 | auth + tenant      | Event history            |
| `/app/users`                  | auth + tenant      | User management          |
| `/app/users/:id/face`         | auth + tenant      | Face enrollment          |
| `/app/settings`               | auth + tenant      | Company settings         |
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
| POST   | `/api/v1/superadmin/models`        | Upload global AI model   |
| GET    | `/api/v1/superadmin/models`        | List all AI models       |
| PUT    | `/api/v1/superadmin/models/{id}`   | Update AI model          |

### Users

| Method | Endpoint                    | Access        | Description          |
|--------|-----------------------------|---------------|----------------------|
| GET    | `/api/v1/users`             | Admin+        | List users           |
| GET    | `/api/v1/users/{id}`        | Any auth      | User detail          |
| PUT    | `/api/v1/users/{id}`        | Admin+        | Update user          |
| DELETE | `/api/v1/users/{id}`        | Admin+        | Soft delete          |
| POST   | `/api/v1/users/{id}/face`   | Admin+        | Upload face image    |

### Locations, Cameras, Pipelines, Events, Settings

Full CRUD endpoints -- see `http://localhost:8000/docs` for interactive API docs.

### WebSocket

| Protocol | Endpoint                             | Description                   |
|----------|--------------------------------------|-------------------------------|
| WS       | `/api/v1/ws/stream/{pipeline_id}`    | Live video stream (frames)    |
| WS       | `/api/v1/ws/events`                  | Real-time event notifications |

## Core Features

- **Multi-Tenant Architecture** -- Data isolation via `company_id` + Row-Level filtering
- **Dynamic AI Pipeline** -- Pair any camera + AI model with custom JSONB configuration
- **Face Recognition** -- pgvector `Vector(512)` for InsightFace face embeddings
- **RBAC** -- Superadmin > Company Admin > User role hierarchy with JWT enforcement
- **Real-time Streaming** -- WebSocket + HLS dual-mode with Redis Pub/Sub
- **Scalable GPU Workers** -- Scale AI workers via `docker compose up --scale worker=N`
- **Notification System** -- LINE Notify + Webhook alerts, auto-triggered by `event_consumer.py` background task
- **Event Pipeline** -- Worker publishes to Redis -> `event_consumer` persists to DB + sends notifications automatically
- **Event Status Workflow** -- Events track pending/handled/dismissed status with `handled_by` and `handled_at`
- **Alarm Picture Wall** -- Dashboard grid showing latest detection snapshots with confidence bars
- **Pop-up + Sound Alerts** -- Real-time toastr popups + audio alerts on AI detection via WebSocket
- **Alarm Badge** -- Pending alarm count badge on Events nav item, live-updated via WebSocket
- **Live Stream Screenshot** -- Capture button downloads current frame as PNG from live stream
- **Multi-Protocol Cameras** -- Support RTSP, RTMP, HTTP, GB28181 protocols via `stream_url` + `protocol` field
- **Batch Camera Import** -- CSV upload to create multiple cameras at once via `POST /cameras/batch`
- **Video Clip Recording** -- Worker saves MP4 clips on detection events, playable in event detail dialog
- **Resource Check** -- Pipeline start verifies resource availability before enqueuing to worker
- **Algorithm Storehouse** -- 119 built-in AI algorithms in 12 categories with marketplace UI, search, and detail dialogs
- **Multi-Model Cascading** -- Pipeline supports N algorithms per camera with conditional execution and interval-based skipping
- **Zoneless + Signals** -- Angular 21 zoneless change detection with reactive Signals throughout all 23 components
- **TailwindCSS v4** -- PostCSS-based with `.postcssrc.json`, separate CSS import for Angular compatibility
- **Cyber Dark UI** -- SOC-style dark theme with glow effects, scanline grid, animated indicators
- **Internationalization** -- Thai and English via ngx-translate
- **Webcam Capture** -- Face enrollment via webcam or file upload with InsightFace vector extraction
- **Data Export** -- Excel (xlsx) and PDF (jsPDF) reports for events and users
- **Dashboard Charts** -- ECharts bar/pie charts + per-camera online/offline status grid
- **CRUD Dialogs** -- MatDialog forms for all entities (companies, locations, cameras, pipelines, users)
- **Face Embedding** -- Auto-extracts 512-dim InsightFace vector via `embedding_service.py`

## UI Design System (Cyber Dark SOC)

The frontend uses a unified dark theme inspired by Security Operation Centers:

| Element             | Pattern                                                    |
|---------------------|------------------------------------------------------------|
| Page headers        | Title (text-primary) + subtitle (text-muted)               |
| Tables              | `cyber-border` wrapper, `hover:!bg-white/[0.02]` rows     |
| Status badges       | `status-live` (green glow pulse) / `status-offline` (red)  |
| Action buttons      | Gradient `cyan->blue` or `purple->blue`, `!rounded-xl`     |
| Icon circles        | `rgba(accent, 0.1)` background in `rounded-lg`            |
| ID/code values      | `font-mono` in dark `bg-input` badge                       |
| Confidence bars     | Progress bar colored by level (green/orange/red)           |
| Form labels         | `text-xs font-semibold uppercase tracking-wider`           |
| Cards               | `var(--bg-card)` + `cyber-border` (glow on hover)         |
| Login               | Split-screen: animated orbs left + form right              |
| Live stream         | Corner brackets, REC badge, timestamp overlay, metadata panel |
| CRUD dialogs        | MatDialog with labeled fields, save/cancel, toastr feedback |
| Event detail        | Snapshot image viewer + JSON payload display in dialog     |
| Camera grid         | Card view with thumbnail placeholder + table/grid toggle   |

Color accents by context: cyan (general), purple (admin/AI), green (active/success), orange (warnings), red (errors/stop).

## Database Schema

9 tables with UUID primary keys and `company_id` tenant isolation:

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
| `algorithm_definitions` | 103 built-in AI algorithms in 12 categories |

## Environment Variables

| Variable                       | Description                     | Default                    |
|--------------------------------|---------------------------------|----------------------------|
| `DATABASE_URL`                 | PostgreSQL connection string    | Required                   |
| `REDIS_URL`                    | Redis connection string         | `redis://localhost:6379/0` |
| `SECRET_KEY`                   | JWT signing key                 | Required                   |
| `ALGORITHM`                    | JWT algorithm                   | `HS256`                    |
| `ACCESS_TOKEN_EXPIRE_MINUTES`  | Token expiry in minutes         | `30`                       |
| `CORS_ORIGINS`                 | Allowed CORS origins (JSON)     | `["http://localhost:4200"]`|
| `DEBUG`                        | Enable debug mode               | `false`                    |
| `WORKER_CONCURRENCY`           | Max concurrent pipelines        | `4`                        |
| `WORKER_DEVICE`                | Inference device                | `cuda:0` (Docker GPU), `cpu` |
| `DEFAULT_CONFIDENCE_THRESHOLD` | AI detection threshold          | `0.5`                      |

## License

Proprietary -- All rights reserved.
