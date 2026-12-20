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
| Train | Core registry train when `AI_CORE_TRAIN` is on | Default core `TRAIN_BACKEND=stub` completes jobs **without** YOLO weights. IVAP then fails the job with that evidence. Real weights need `TRAIN_BACKEND=ultralytics` (`docker-compose.registry.gpu.yml`). |

URL resolution lives in `ivap_vision/ai_core_urls.py`.

## Tests

```bash
cd backend
pytest tests/test_ai_core_mgmt_url.py tests/test_ai_core_gateway_cutover.py \
  tests/test_ai_core_face_cutover.py tests/test_ai_core_vision_cutover.py \
  tests/test_ai_core_registry_cutover.py tests/test_ai_core_live_face.py \
  tests/test_ai_core_train_cutover.py -q
```
