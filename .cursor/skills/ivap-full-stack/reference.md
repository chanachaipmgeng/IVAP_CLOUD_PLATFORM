# IVAP Full-Stack Reference

## Repo layout (change impact)

| Path | Role |
|------|------|
| `backend/app/api/v1/endpoints/` | HTTP routes |
| `backend/app/services/` | Business logic |
| `backend/app/schemas/` | Request/response models |
| `backend/app/models/` | SQLAlchemy models |
| `backend/worker/` | Inference, training, playground, face enroll |
| `frontend/src/app/core/services/` | API clients |
| `frontend/src/app/core/models/` | TypeScript interfaces |
| `frontend/src/app/features/` | Lazy-loaded pages |
| `frontend/src/assets/i18n/` | `en.json`, `th.json` |
| `docker-compose.yml` | api, worker, training-worker, postgres, redis, … |

## Local services (AGENTS.md)

| Service | Port | Command |
|---------|------|---------|
| PostgreSQL | 5432 | `docker start postgres` |
| Redis | 6379 | `docker start redis` |
| API | 8000 | `uvicorn app.main:app --reload` in `backend/` |
| Frontend | 4200 | `npx ng serve` in `frontend/` |

Dirs for local API: `/app/snapshots`, `/app/clips`, `/app/playground` (or project-equivalent paths from `.env`).

## Event pipeline (detection → UI)

```
Worker → Redis ai_vision:events → event_consumer (API lifespan) → DB + notify_event
Frontend → WebSocketService.connectEvents() → toasts / AlarmStore / dashboards
```

Pipeline lifecycle: channel `ai_vision:pipeline_status` (not mixed with detection events).

## Live stream (pipeline WS)

```
Browser webcam → WS /ws/browser-ingest/{feed_id} → Redis list ai_vision:browser_ingest:{feed_id}
       ↓
pipeline_runner (stream_fps_limiter, _decode_browser_latest) → publish ai_vision:stream:{pid} (JPEG)
       ↓ parallel background task
_run_ai_pass → inference → ai_vision:stream_meta:{pid} (bbox_overlay) + ai_vision:events (on trigger)
       ↓
API /ws/stream/{pid} (coalesce JPEG + forward metadata) → ws-blob-canvas + optional bbox-overlay
```

Defaults: **`target_fps=12`**, **`ai_fps=6`**, **`bbox_overlay=true`**, **`stream_jpeg_quality=72`**. **`vision_service.start_pipeline`** fills missing FPS defaults.

## AI Studio train flow

```
POST /ai-studio/train → DB job → Redis ai_vision:training_queue → training_worker
List UI: GET /ai-studio/train (+ dataset_name enrichment in ai_studio_service)
Progress: poll list or GET .../progress; metrics in job.metrics + run-artifacts endpoints
```

## Cursor rules (always-on / scoped)

| Rule | Scope |
|------|--------|
| `project-overview.mdc` | Always |
| `enterprise-platform.mdc` | Always |
| `angular-frontend-core.mdc` | Always |
| `angular-frontend.mdc` | `frontend/src/**/*` |
| `python-backend.mdc` | Backend Python |
| `api-endpoints.mdc` | API routes |

## Test credentials (seed_mockup)

| Role | Email | Password |
|------|-------|----------|
| Superadmin | admin@ivap.io | password123 |
| Company admin | admin@acmemfg.com | password123 |

## Related skills in this repo

- `.cursor/skills/enterprise-platform/` — flags, adapters, migrations, versioning
- `.cursor/skills/ai-studio-gpu-training/` — CUDA OOM, resume, smoke script
