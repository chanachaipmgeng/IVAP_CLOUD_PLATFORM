# IVAP_CLOUD_PLATFORM

**Intelligent Video Analytics Platform** -- แพลตฟอร์มวิเคราะห์ภาพวิดีโอจากกล้องวงจรปิดอัจฉริยะแบบ Multi-Tenant SaaS

## Overview

ระบบ AI Camera Vision ที่รองรับลูกค้าหลายบริษัทในระบบเดียว (Multi-Tenant) สามารถจับคู่กล้อง RTSP กับโมเดล AI ได้อย่างยืดหยุ่น พร้อมขยายสเกลผ่าน Docker containers รองรับ GPU acceleration สำหรับ AI inference

## Architecture

```
┌─────────────────┐     ┌──────────────────────────────┐
│  Angular         │────▶│  FastAPI Backend              │
│  Frontend        │◀────│  (API Gateway + WebSocket)    │
└─────────────────┘     └──────┬──────────┬────────────┘
                               │          │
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

| Layer       | Technology                                |
|-------------|-------------------------------------------|
| Frontend    | Angular (planned)                         |
| Backend     | FastAPI (Python 3.12, fully async)         |
| Database    | PostgreSQL 16 + pgvector                  |
| Cache/Queue | Redis 7 (Pub/Sub + Task Queue)            |
| AI Runtime  | PyTorch, OpenCV, Ultralytics YOLO, InsightFace |
| Auth        | JWT (python-jose) + bcrypt                |
| ORM         | SQLAlchemy 2.0 (Async + asyncpg)          |
| Migration   | Alembic (Async)                           |
| Deploy      | Docker Compose + NVIDIA Container Toolkit |

## Project Structure

```
IVAP_CLOUD_PLATFORM/
├── backend/
│   ├── app/                          # FastAPI application
│   │   ├── main.py                   # App entry point + lifespan
│   │   ├── core/                     # Config, security, dependencies, exceptions
│   │   ├── db/                       # SQLAlchemy engine & base classes
│   │   ├── models/                   # ORM models (8 tables)
│   │   │   ├── tenant.py            #   Company, Location
│   │   │   ├── user.py              #   User (with pgvector face_embedding)
│   │   │   ├── vision.py            #   Camera, AIModel, Pipeline
│   │   │   ├── event.py             #   Event
│   │   │   └── setting.py           #   CompanySetting
│   │   ├── schemas/                  # Pydantic v2 request/response schemas
│   │   ├── services/                 # Business logic layer (8 services)
│   │   ├── api/v1/endpoints/         # REST & WebSocket endpoints (9 routers)
│   │   │   ├── auth.py              #   Login, register, /me
│   │   │   ├── superadmin.py        #   Company & global AI model management
│   │   │   ├── users.py             #   User CRUD + face upload
│   │   │   ├── locations.py         #   Location CRUD
│   │   │   ├── cameras.py           #   Camera CRUD
│   │   │   ├── pipelines.py         #   Pipeline CRUD + start/stop
│   │   │   ├── events.py            #   Event history queries
│   │   │   ├── settings.py          #   Company notification settings
│   │   │   └── websockets.py        #   Live stream + event notifications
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
│   │   └── versions/                 # Migration scripts
│   │       └── 001_initial_schema.py # Initial tables + extensions
│   ├── scripts/                      # Utility scripts
│   │   └── seed.py                   # Create first superadmin user
│   ├── tests/                        # Pytest test suite
│   ├── docker-compose.yml            # API + Worker + PostgreSQL + Redis
│   ├── Dockerfile                    # API image (python:3.12-slim)
│   ├── Dockerfile.worker             # Worker image (nvidia/cuda)
│   ├── requirements.txt              # API dependencies
│   └── requirements.worker.txt       # Worker dependencies (torch, ultralytics)
└── frontend/                         # Angular app (planned)
```

## Quick Start

### Prerequisites

- Python 3.12+
- Docker & Docker Compose
- NVIDIA GPU + NVIDIA Container Toolkit (for AI Workers)

### 1. Start Infrastructure

```bash
cd backend
docker compose up -d postgres redis
```

### 2. Setup Backend

```bash
cd backend
python -m venv .venv
# Linux/Mac:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env    # Edit with your settings
```

### 3. Run Migrations

```bash
alembic upgrade head
```

### 4. Create Superadmin

```bash
python -m scripts.seed
```

### 5. Start API Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/docs

### 6. Start AI Worker (requires GPU)

```bash
pip install -r requirements.worker.txt
python -m worker.main
```

### 7. Run Tests

```bash
pytest -v
```

## Docker Deployment (Full Stack)

```bash
cd backend
docker compose up -d
```

Scale AI workers:

```bash
docker compose up -d --scale worker=3
```

Services:

| Service    | Port   | Description                          |
|------------|--------|--------------------------------------|
| api        | 8000   | FastAPI (REST + WebSocket)           |
| worker     | --     | AI Worker (GPU inference, scalable)  |
| postgres   | 5432   | PostgreSQL 16 + pgvector             |
| redis      | 6379   | Redis 7 (Pub/Sub + Task Queue)       |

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

### Locations

| Method | Endpoint                      | Access        | Description          |
|--------|-------------------------------|---------------|----------------------|
| GET    | `/api/v1/locations`           | Any auth      | List locations       |
| POST   | `/api/v1/locations`           | Admin+        | Create location      |
| GET    | `/api/v1/locations/{id}`      | Any auth      | Location detail      |
| PUT    | `/api/v1/locations/{id}`      | Admin+        | Update location      |
| DELETE | `/api/v1/locations/{id}`      | Admin+        | Delete location      |

### Cameras

| Method | Endpoint                    | Access        | Description          |
|--------|-----------------------------|---------------|----------------------|
| GET    | `/api/v1/cameras`           | Any auth      | List cameras         |
| POST   | `/api/v1/cameras`           | Admin+        | Create camera        |
| GET    | `/api/v1/cameras/{id}`      | Any auth      | Camera detail        |
| PUT    | `/api/v1/cameras/{id}`      | Admin+        | Update camera        |
| DELETE | `/api/v1/cameras/{id}`      | Admin+        | Delete camera        |

### Pipelines (Camera + AI Model pairing)

| Method | Endpoint                          | Access    | Description        |
|--------|-----------------------------------|-----------|--------------------|
| GET    | `/api/v1/pipelines`               | Any auth  | List pipelines     |
| POST   | `/api/v1/pipelines`               | Admin+    | Create pipeline    |
| GET    | `/api/v1/pipelines/{id}`          | Any auth  | Pipeline detail    |
| PUT    | `/api/v1/pipelines/{id}`          | Admin+    | Update pipeline    |
| POST   | `/api/v1/pipelines/{id}/start`    | Admin+    | Start pipeline     |
| POST   | `/api/v1/pipelines/{id}/stop`     | Admin+    | Stop pipeline      |

### Events

| Method | Endpoint                    | Access    | Description                          |
|--------|-----------------------------|-----------|--------------------------------------|
| GET    | `/api/v1/events`            | Any auth  | List events (filter by date/type)    |
| GET    | `/api/v1/events/{id}`       | Any auth  | Event detail                         |

### Settings (Company Configuration)

| Method | Endpoint                          | Access       | Description                |
|--------|-----------------------------------|--------------|----------------------------|
| GET    | `/api/v1/settings`                | Company Admin| Get company settings       |
| PUT    | `/api/v1/settings/notifications`  | Company Admin| Update LINE/webhook config |
| PUT    | `/api/v1/settings/ai-config`      | Company Admin| Update default AI config   |

### WebSocket

| Protocol | Endpoint                             | Description                   |
|----------|--------------------------------------|-------------------------------|
| WS       | `/api/v1/ws/stream/{pipeline_id}`    | Live video stream (frames)    |
| WS       | `/api/v1/ws/events`                  | Real-time event notifications |

WebSocket authentication: pass JWT via `?token=<jwt>` query parameter.

## Core Features

- **Multi-Tenant Architecture** -- Data isolation via `company_id` + Row-Level filtering
- **Dynamic AI Pipeline** -- Pair any camera + AI model with custom JSONB configuration
- **Face Recognition** -- pgvector `Vector(512)` for InsightFace face embeddings with cosine similarity search
- **RBAC** -- Superadmin > Company Admin > User role hierarchy with JWT enforcement
- **Real-time Streaming** -- WebSocket + Redis Pub/Sub for live video frames and event notifications
- **Scalable GPU Workers** -- Scale AI workers independently via `docker compose up --scale worker=N`
- **Notification System** -- Company-level LINE Notify and webhook configuration
- **Event History** -- Queryable event log with filtering by type, pipeline, and date range

## Database Schema

8 tables with UUID primary keys and `company_id` tenant isolation:

| Table              | Description                                    |
|--------------------|------------------------------------------------|
| `companies`        | Tenant organizations                           |
| `locations`        | Physical sites per company                     |
| `users`            | Users with role and optional face embedding     |
| `cameras`          | RTSP camera sources per location               |
| `ai_models`        | AI model registry (YOLO, InsightFace, etc.)    |
| `pipelines`        | Camera + AI Model pairings with JSONB config   |
| `events`           | Detection events with payload and snapshots    |
| `company_settings` | Notification and AI default configurations     |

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
| `DEFAULT_CONFIDENCE_THRESHOLD` | AI detection threshold          | `0.5`                      |

## License

Proprietary -- All rights reserved.
