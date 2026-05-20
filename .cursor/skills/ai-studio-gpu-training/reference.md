# AI Studio GPU training — reference

## `smoke_training_resume.py`

**Path:** `backend/scripts/smoke_training_resume.py`

**Prereqs:** `api`, `redis`, `postgres`, `pgbouncer`, `training-worker` healthy; mockup login default `admin@acmemfg.com` / `password123`.

**Env:**

| Variable | Default |
|----------|---------|
| `API_BASE_URL` | `http://127.0.0.1:8000/api/v1` |
| `COMPOSE_PROJECT_DIR` | repo root (parent of `backend/`) |
| `SMOKE_DEVICE` | `cuda:0` |

**Flow:**

1. Create dataset + upload minimal YOLO zip (real JPEG from picsum).
2. `POST /ai-studio/train` with small `epochs` (30), `batch_size` 2, `imgsz` 320.
3. Poll until `running`, progress ≥ 5%, and `last.pt` ≥ 500 KB on api volume.
4. `docker compose stop -t 0 training-worker` (not API cancel alone).
5. `POST .../cancel` → expect `failed`.
6. `docker compose start training-worker`.
7. `POST .../resume` → poll until `completed`.

**Why stop container:** `POST /cancel` does not kill the Ultralytics process; without stopping the worker, the job may finish as `completed` and resume is unnecessary.

## Ultralytics dataset minimum

Synthetic 1×1 JPEGs can yield `ValueError: not enough values to unpack` in `get_labels` — use real images in the zip (smoke script downloads one 128×128 JPEG, duplicated with labels).

## Cancel vs running worker

| Action | DB | GPU process |
|--------|-----|-------------|
| `POST /train/{id}/cancel` | `failed`, message "Cancelled by user" | May continue until epoch end |
| `docker compose stop training-worker` | Stays `running` until cancel API | Process killed |

Recommended interrupt sequence for stuck training: stop worker → cancel → start worker → resume if `last.pt` exists.
