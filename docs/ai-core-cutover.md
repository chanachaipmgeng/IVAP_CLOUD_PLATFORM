# AI Core dual-path cutover (IVAP)

Opt-in wiring from IVAP to shared **ai-core-service**. Empty env keeps every
local product path (InsightFace enroll, YOLO detect, Postgres model catalog).

## Env

| Variable | Role |
|---|---|
| ``AI_CORE_API_KEY`` | Shared ``X-API-Key`` (required for any process flag) |
| ``AI_CORE_URL`` | LLM gateway base (`apps/gateway` :8088) |
| ``AI_CORE_FACE_URL`` | Face-inference (`apps/face` :8089) |
| ``AI_CORE_VISION_URL`` | Vision YOLO detect (`apps/vision` :8090) |
| ``AI_CORE_REGISTRY_URL`` | Model-registry dual-write (`apps/registry` :8091) |
| ``AI_CORE_MGMT_URL`` | Management BFF (`apps/mgmt` :8093). When a process URL is empty, resolves to ``{mgmt}/v1/core/{gateway\|face\|vision\|registry}``. **Explicit process URLs always win.** |

See ``backend/.env.example``.

## Surfaces

| Process | Local fallback | Cutover module |
|---|---|---|
| Gateway (LLM) | No first-party chat/LLM caller today — client is ready for future use | ``app/services/ai_core/client.py`` |
| Face | InsightFace enroll extract / quality | ``app/services/ai_core_face.py`` (+ worker enroll) |
| Vision | Local YOLO in ``ivap_vision`` | ``ivap_vision/ai_core_vision.py`` |
| Registry | Tenant Postgres catalog SoT | ``app/services/ai_core_registry.py`` (best-effort dual-write) |

URL resolution lives in ``ivap_vision/ai_core_urls.py`` (importable from API + worker).

## Tests

```bash
cd backend
pytest tests/test_ai_core_mgmt_url.py tests/test_ai_core_gateway_cutover.py \
  tests/test_ai_core_face_cutover.py tests/test_ai_core_vision_cutover.py \
  tests/test_ai_core_registry_cutover.py -q
```
