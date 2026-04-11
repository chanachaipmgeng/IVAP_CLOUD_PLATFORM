# IVAP_CLOUD_PLATFORM

**Intelligent Video Analytics Platform** — แพลตฟอร์มวิเคราะห์ภาพวิดีโอจากกล้องวงจรปิดอัจฉริยะแบบ Multi-Tenant SaaS

## Overview

ระบบ AI Camera Vision ที่รองรับลูกค้าหลายบริษัทในระบบเดียว (Multi-Tenant) สามารถจับคู่กล้อง RTSP กับโมเดล AI ได้อย่างยืดหยุ่น พร้อมขยายสเกลผ่าน Docker containers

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
                              └───────────────────────┘
```

## Tech Stack

| Layer       | Technology                              |
|-------------|-----------------------------------------|
| Frontend    | Angular                                 |
| Backend     | FastAPI (Python 3.12, Async)            |
| Database    | PostgreSQL 16 + pgvector                |
| Cache/Queue | Redis 7                                 |
| AI Runtime  | PyTorch, OpenCV, YOLO, InsightFace      |
| Auth        | JWT (python-jose) + bcrypt              |
| ORM         | SQLAlchemy 2.0 (Async)                  |
| Migration   | Alembic (Async)                         |
| Deploy      | Docker Compose + NVIDIA Container Toolkit|

## Project Structure

```
IVAP_CLOUD_PLATFORM/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── core/                # Config, security, dependencies, exceptions
│   │   ├── db/                  # SQLAlchemy engine & base
│   │   ├── models/              # ORM models (Company, User, Camera, Pipeline, Event)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # Business logic layer
│   │   ├── api/v1/endpoints/    # REST & WebSocket endpoints
│   │   └── utils/               # Image processing helpers
│   ├── alembic/                 # Database migrations
│   ├── tests/                   # Pytest test suite
│   ├── docker-compose.yml       # API + PostgreSQL + Redis
│   ├── Dockerfile               # Multi-stage build
│   └── requirements.txt         # Python dependencies
└── frontend/                    # Angular app (TBD)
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
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # Edit with your settings
```

### 3. Run Migrations

```bash
alembic upgrade head
```

### 4. Start Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: `http://localhost:8000/docs`

### 5. Run Tests

```bash
pytest -v
```

## API Endpoints

| Method | Endpoint                          | Description                |
|--------|-----------------------------------|----------------------------|
| POST   | `/api/v1/auth/login`              | Login, returns JWT         |
| POST   | `/api/v1/auth/register`           | Register user (superadmin) |
| GET    | `/api/v1/auth/me`                 | Current user info          |
| GET    | `/api/v1/users`                   | List users (by company)    |
| GET    | `/api/v1/users/{id}`              | User detail                |
| PUT    | `/api/v1/users/{id}`              | Update user                |
| DELETE | `/api/v1/users/{id}`              | Soft delete user           |
| POST   | `/api/v1/cameras`                 | Create camera              |
| GET    | `/api/v1/cameras`                 | List cameras               |
| POST   | `/api/v1/ai-models`               | Create AI model            |
| GET    | `/api/v1/ai-models`               | List AI models             |
| POST   | `/api/v1/pipelines`               | Create pipeline            |
| POST   | `/api/v1/pipelines/{id}/start`    | Start pipeline             |
| POST   | `/api/v1/pipelines/{id}/stop`     | Stop pipeline              |
| WS     | `/api/v1/ws/stream/{pipeline_id}` | Live video stream          |
| WS     | `/api/v1/ws/events`               | Real-time events           |

## Core Features

- **Multi-Tenant Architecture** — Data isolation via `company_id` on every table
- **Dynamic AI Pipeline** — Pair any camera + AI model with custom JSONB config
- **Face Recognition Ready** — pgvector column for face embeddings (cosine similarity)
- **RBAC** — Superadmin > Company Admin > User role hierarchy
- **Real-time Streaming** — WebSocket + Redis Pub/Sub for live video & events
- **Scalable Workers** — Scale AI workers independently via `docker compose up --scale`

## Environment Variables

| Variable                     | Description                  | Default                    |
|------------------------------|------------------------------|----------------------------|
| `DATABASE_URL`               | PostgreSQL connection string | Required                   |
| `REDIS_URL`                  | Redis connection string      | `redis://localhost:6379/0` |
| `SECRET_KEY`                 | JWT signing key              | Required                   |
| `ALGORITHM`                  | JWT algorithm                | `HS256`                    |
| `ACCESS_TOKEN_EXPIRE_MINUTES`| Token expiry in minutes      | `30`                       |
| `CORS_ORIGINS`               | Allowed CORS origins         | `["http://localhost:4200"]`|
| `DEBUG`                      | Enable debug mode            | `false`                    |

## Docker Deployment

```bash
cd backend
docker compose up -d
```

Services:
- **api** — FastAPI on port `8000`
- **postgres** — PostgreSQL (pgvector) on port `5432`
- **redis** — Redis on port `6379`

## License

Proprietary — All rights reserved.
