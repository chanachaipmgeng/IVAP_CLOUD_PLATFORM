# AI Core cutover (IVAP)

When `AI_CORE_API_KEY` plus a process URL or `AI_CORE_MGMT_URL` are set, IVAP
calls shared **ai-core-service** as the live path. Local InsightFace / YOLO /
Ultralytics stay off unless `AI_CORE_DIRECT_FALLBACK=true` or `AI_CORE_TRAIN=false`
for local-dev.

## Env

| Variable | Role |
|---|---|
| `AI_CORE_API_KEY` | Shared `X-API-Key` (required for any process flag) |
| `AI_CORE_URL` | LLM gateway base (`apps/gateway` :8088) |
| `AI_CORE_FACE_URL` | Face-inference (`apps/face` :8089) |
| `AI_CORE_VISION_URL` | Vision YOLO detect (`apps/vision` :8090) |
| `AI_CORE_REGISTRY_URL` | Model-registry (`apps/registry` :8091) |
| `AI_CORE_MGMT_URL` | Management BFF (`apps/mgmt` :8093). Empty process URLs resolve to `{mgmt}/v1/core/{gateway\|face\|vision\|registry}`. **Explicit process URLs always win.** |
| `AI_CORE_DIRECT_FALLBACK` | Default `false`. `true` restores local-dev fallback. |
| `AI_CORE_TRAIN` | Default `true` when registry cutover is on. Hands train jobs to `POST /v1/datasets/stage` + `POST /v1/train/jobs`. |

See `backend/.env.example`.

## Surfaces

| Process | Live path when core is on | Notes |
|---|---|---|
| Gateway (LLM) | Client ready; IVAP has no first-party chat caller today | `app/services/ai_core/client.py` |
| Face enroll / quality | Core detect / embed / quality | `app/services/ai_core_face.py` |
| Live CCTV face | Core `POST /v1/vision/face/embed` with `maxFaces` > 1 | Core Face returns bbox `{x,y,width,height,score}` + 512-d embedding, mapped to IVAP `[x1,y1,x2,y2]`. |
| Vision detect | Core `/v1/vision/detect` | Tracking (`model.track`) stays local: core detect has no track ids. |
| Registry | Dual-write catalog + optional train | Tenant Postgres stays catalog SoT. |
| Version compare | `POST /api/v1/ai-models/{id}/versions/compare` | Calls core `POST /v1/models/{modelKey}/compare` for two versions of one key. The tenant page `/app/ai-studio/compare` still compares two differently named models from Postgres evaluations. |
| OCR | Worker plugin `text_recognition` posts a JPEG to `{AI_CORE_MGMT_URL}/v1/core/ocr` | Empty text when the key or core is missing. `license_plate` stays not runtime-ready until a plate detector weight exists. Compose mounts `backend/worker` and `backend/app` into the worker, not `backend/ivap_vision`, so a new OCR module needs `docker compose build worker` before the next recreate. |
| Train | Core registry train when `AI_CORE_TRAIN` is on | Default core `TRAIN_BACKEND=stub` completes jobs **without** YOLO weights. IVAP then fails the job with that evidence. Real weights need the GPU overlay (`TRAIN_BACKEND=ultralytics`, `TRAIN_DEVICE=0`). |

URL resolution lives in `ivap_vision/ai_core_urls.py`.

## Real YOLO train on GPU

IVAP keeps `AI_CORE_TRAIN=true`. The registry process must run with the GPU overlay so train jobs return a `.pt` artifact instead of stub text:

```bash
cd ai-core-service
docker compose -f deploy/docker-compose.yml \
  -f deploy/docker-compose.registry.yml \
  -f deploy/docker-compose.registry.gpu.yml up --build -d registry
```

That overlay sets `TRAIN_BACKEND=ultralytics` and `TRAIN_DEVICE=0`. The GPU image keeps `yolov8n.pt` under `/models`; train resolves a bare weight name to that file so Ultralytics does not download into a non-writable working directory. Confirm `/v1/train/jobs` finishes with a downloadable weight file. A stub completion still fails the IVAP job.

The training worker zips only the pinned dataset version directory and skips `versions/`. Promote stores that version's class names on the tenant model.

## Tests

```bash
cd backend
pytest tests/test_ai_core_mgmt_url.py tests/test_ai_core_gateway_cutover.py \
  tests/test_ai_core_face_cutover.py tests/test_ai_core_vision_cutover.py \
  tests/test_ai_core_registry_cutover.py tests/test_ai_core_live_face.py \
  tests/test_ai_core_train_cutover.py tests/test_ivap_train_loop.py \
  tests/test_ai_core_ocr.py tests/test_model_version_compare.py -q
```
