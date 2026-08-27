# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

IVAP (Intelligent Video Analytics Platform) is a multi-tenant SaaS for AI camera analytics (PPE/safety detection). The first customer is Thai, so the UI, docs, and much of the codebase are bilingual (Thai + English). The platform pairs RTSP cameras with YOLO/InsightFace AI models to detect events in real time.

## Architecture

Four main components, orchestrated by `docker-compose.yml` (~15 services):

- **Backend API** — FastAPI (async), `backend/app/` — REST `/api/v1/*`, WebSocket, background tasks
- **AI Worker** — asyncio process, `backend/worker/` — RTSP capture → inference → events/streams. Same `Dockerfile.worker` builds the training worker too.
- **Frontend** — Angular 21 (Nx monorepo), `frontend/apps/frontend/` — Material 3, ngx-translate, zoneless + Signals
- **Infra** — PostgreSQL 16 + pgvector, PgBouncer, Redis 7, Prometheus/Grafana/Loki, optional Kafka/ClickHouse/Triton/MediaMTX

### Backend layers

```
api/v1/endpoints/   ← HTTP/WS routing only; no business logic
services/           ← business logic (~64 files); receives db: AsyncSession as first arg
models/             ← SQLAlchemy ORM
schemas/            ← Pydantic request/response
core/               ← config, dependencies, security, exceptions
```

The `get_db()` dependency owns commit/rollback per request. Services call `await db.flush()` + `await db.refresh(obj)` but **never** `db.commit()` themselves.

### Multi-tenancy

Every tenant is a `companies` row. All data is scoped by `company_id` (FK CASCADE). Use `resolve_tenant_company_id(user, company_id)` to distinguish superadmins (may specify any company) from tenant users (forced to their own `company_id`).

### Feature flags

- **Deploy-level**: `ENABLE_*` env vars. **FE canonical snapshot:** `GET /system/features` (`SystemFeaturesService`). **Backend gates:** `FeatureFlagsService` (`app/services/feature_flags.py`) — keep env names aligned (`ai_studio` / `ENABLE_AI_STUDIO`, etc.). SMS stub is fail-closed until `ENABLE_SMS_GATEWAY`.
- **Per-tenant overrides**: `Company.feature_overrides` (JSONB) is merged into `/system/features` for authenticated users. Whitelisted in `OVERRIDABLE_FEATURE_KEYS` in `app/api/v1/endpoints/system_features.py` (bool-only). Adding a new overridable flag requires updating both that whitelist and the superadmin company dialog in the frontend.

### AI Worker internals

- `worker/main.py` — Redis control pubsub + task queue (`ai_vision:task_queue`); handlers run concurrently (capped); stop waits for runner confirm
- `worker/pipeline_runner.py` — 1 instance per pipeline (camera → inference → events/streams); confirms DB `running` after first frame / `stopped` in `finally`
- `worker/adapters/` — pluggable detection strategies: `yolo_detection_adapter`, `insightface_adapter`, `custom_logic_adapter`
- Cascade inference uses `ai_config.models[]` (not `cascade.models[]` directly). Legacy presets are expanded by `_expand_cascade_models_config()`.
- **Model cache**: `model_cache.py` ref-counts YOLO + InsightFace; face inference lock is **per wrapper instance**. Warmup holds refs until worker exit. Playground must use `WORKER_DEVICE` (same cache key as pipelines).
- **Triton** (`INFERENCE_BACKEND=triton`): YOLO via async gRPC when weight basename is in `TRITON_YOLO_WEIGHTS` (or single `TRITON_YOLO_WEIGHT`, default `yolov8n.pt`) and tracking is off (`yolo_eligible` → `triton_yolo_model_name`); PPE uses separate repo `ivap_th_ppe_core_v1` (output dims `[7,-1]`). InsightFace = SCRFD detect local → ArcFace embed on Triton (`predict_face_embeddings_sync`) with local-rec fallback + 30s cooldown. Export: `scripts/export_to_triton.py` → `triton/model_repository/` (see README there; Blackwell needs image ≥25.02-py3).
- **Never block the event loop**: inference, JPEG encoding, clip write, and image ops go through `asyncio.to_thread(...)`. Detection events publish immediately after snapshot; clip finalize runs as a background task from `clip_buffer` (do not steal RTSP/browser frames inside the AI pass).
- **Live player cap**: frontend `MAX_CONCURRENT_LIVE_PLAYERS` (4) shared by pipelines grid, Command Center, and Video Wall.
- Events: worker `XADD` to `ai_vision:events_stream` + PUBLISH for live WS; API `event_consumer` uses consumer group + XAUTOCLAIM.
- Live JPEG fanout: process-wide `stream_fanout` (one Redis pubsub per channel). Pipeline status channel: `ai_vision:pipeline_status_updates`.
- Singleton background tasks (partition maintenance, materialized view refresh) are guarded by a Redis leader-lock so only one worker instance runs them.

## Commands

### Docker (full stack)

```bash
docker compose build
docker compose up -d postgres redis
docker compose --profile init run --rm db-init   # migrations + seed
docker compose up -d                              # GPU worker (default)
# CPU-only:
docker compose -f docker-compose.yml -f docker-compose.worker-cpu.yml up -d
```

Access: `http://localhost:4200` (frontend), `http://localhost:8000/docs` (API)

Default seed credentials: `admin@ivap.io / password123` (superadmin), `admin@acmemfg.com / password123` (tenant admin)

### Backend

```bash
cd backend
pip install -r requirements.txt

# Lint
ruff check app/

# Tests (run on in-memory SQLite + FakeRedis via conftest — no services needed)
pytest tests/ --tb=short
pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=55
pytest tests/path/to/test_file.py::test_name   # single test

# Migrations
alembic upgrade head
alembic revision --autogenerate -m "description"

# Seed
python -m scripts.seed_mockup
python -m scripts.seed_algorithms
```

CI env vars needed for tests: `DATABASE_URL`, `REDIS_URL`, `RATELIMIT_STORAGE_URI`, `SECRET_KEY`, `APP_NAME`, plus `*_DIR` paths for temp storage (see `.github/workflows/ci.yml`).

**GOTCHA**: `backend/tests/` is not mounted into the API container by default (only `backend/app/` is). For in-container tests/migrations, start with the dev override which mounts `tests/` and `alembic/`: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d`, then `docker compose exec api pytest tests/`. (Without the override: `docker cp` the files first.)

### Frontend

```bash
cd frontend
npm ci --legacy-peer-deps       # Node 20, npm 10.9.4

npx nx serve frontend --host 0.0.0.0 --port 4200   # dev server
npx nx build frontend --configuration production    # prod build
npx nx test frontend --watch=false                  # unit tests (Vitest)
npx nx affected -t lint                             # lint changed files
npm run i18n:check                                  # validate en.json == th.json key sets

# E2E — run against the DEV SERVER (the frontend docker image is a stale prod
# build unless rebuilt). business-flow covers login→location→camera→pipeline→events.
PLAYWRIGHT_BASE_URL=http://127.0.0.1:4250 npx playwright test business-flow
```

E2E gotchas: a fresh browser context auto-opens the onboarding welcome wizard
(suppress with `localStorage.setItem('ivap_welcome_seen','1')` in `addInitScript`);
dialog form-init can wipe values filled during the open animation (use the
`fillStable` helper in `e2e/business-flow.spec.ts`); the events table lives in a
`@defer (on viewport)` block — scroll before asserting on it.

E2E auth: the suite logs in **once** in the `setup` project (`e2e/auth.setup.ts`)
and every other spec reuses `e2e/.auth/tenant.json` via `storageState` — logging
in per-spec trips the per-IP login rate limit under parallel runs. The setup must
tick "remember me" (without it `TokenService` uses sessionStorage, which
storageState does not persist). Specs that exercise the login page itself opt out
with `test.use({ storageState: { cookies: [], origins: [] } })`.

Write assertions **language-agnostic** — the UI ships Thai by default, so match on
component selectors / `data-testid` / Material icon names, never on visible
English text. Inside a `mat-dialog`, dismiss a stray `mat-select` panel by
clicking its `.cdk-overlay-backdrop`, not with `Escape` — `Escape` bubbles up and
closes the whole dialog.

Run `npm run i18n:check` and `npx nx build frontend --configuration=production` after any frontend change before committing.

## Key Conventions

### Backend

- **Exceptions**: use classes from `app/core/exceptions.py` (`NotFoundException`, `ForbiddenException`, `BadRequestException`, etc.) — never `raise HTTPException` directly.
- **DB session ownership**: for HTTP requests the session is owned by `DbSessionMiddleware`, which **commits/rolls back BEFORE the response is sent** (read-your-writes guarantee); `get_db` just yields it. Services still call `await db.flush()`/`refresh()` and **never** `db.commit()`. WebSocket handlers keep the legacy commit-in-teardown path inside `get_db`.
- **JWT signing keys / rotation**: all tokens are signed via the `kid` keyring (`app/core/jwt_keys.py`) and carry their `kid` in the header. `SECRET_KEY` is always in the ring under kid `default` (also what legacy kid-less tokens verify against, and it still derives the Fernet key in `credential_crypto.py` — do **not** rotate `SECRET_KEY` itself). Rotate JWTs by adding a key to `JWT_SIGNING_KEYS` (`{kid: secret}` JSON) + pointing `JWT_ACTIVE_KID` at it, then drop the old key after one refresh-token lifetime. Runbook: `docs/ความปลอดภัยและการปฏิบัติการ.md §5.1`.
- **Auth/token lifecycle**: access+refresh JWTs carry `jti`/`iat`; revocation lives in `token_revocation_service` (jti denylist + per-user `iat` cutoff, TTL-bounded, fail-open on Redis errors). Refresh tokens are single-use (reuse ⇒ revoke-all + audit). Password change / user deactivation must call `revoke_all_for_user`. New-password paths validate via `app/core/password_policy.py` (schema `field_validator`). Login has rate-limit 30/min per IP (loose on purpose — tenants sit behind NAT) **and** per-account lockout (5 fails/15 min), which is the real brute-force control.
- **MFA enrollment policy**: `MFA_REQUIRED_ROLES` (env, platform floor) ∪ `company_settings.security_policy.mfa_required_roles` (tenant, add-only) decides who must enroll TOTP — see `app/services/mfa_policy_service.py`. The verdict is stamped once per token issue as the `mfa_pending` JWT claim (no per-request query); `get_current_user` then 403s `MFA_ENROLLMENT_REQUIRED` for every path outside `_MFA_ENROLLMENT_ALLOWED_SUFFIXES`. `/auth/refresh` stays open — it is how a freshly enrolled user trades the restricted token for a full one. A required user cannot self-disable MFA. Enrollment QR is rendered server-side as inline SVG (`segno`) so the otpauth URL never becomes a cacheable GET.
- **API responses are never cacheable**: `APIHeadersMiddleware` adds `Cache-Control: no-store` to everything under `/api/` — keep it that way; only the media mounts are cacheable/immutable.
- **Config**: `app/core/config.py` → `get_settings()` (cached LRU). Supports Docker secrets via `*_FILE` env vars. `ENVIRONMENT=production` triggers fail-fast validation.
- **Audit**: all mutations affecting tenant data or security must call `audit_service.record(...)`. The `audit_logs` table is append-only (DB trigger in migration `038`) — no UPDATE/DELETE.
- **Quotas**: `company_quota_service.py` enforces camera/pipeline/storage limits at creation time.
- **Tenant offboarding (media)**: `tenant_offboarding_service.py` + `scripts/offboard_tenant_media.py` delete every media blob a company owns on disk (DB cascade never touches the volumes). Media-only by design — `audit_logs` is append-only and RESTRICTs the `companies` delete, so purging DB rows is a separate decision. dry-run by default; `--confirm <slug>` to delete; audits `tenant.media_purged`. Runbook: `docs/ความปลอดภัยและการปฏิบัติการ.md §6.1`.
- **RBAC**: gate endpoints with `require_permission("resource:action")`. Enabled via `ENABLE_RBAC_AUTH=1`.
- **Logging**: `logging.getLogger(__name__)` — no `print`. PII/secrets are redacted from every log record by a `LogRecordFactory` (`app/utils/log_scrub.py`, installed in lifespan, `LOG_PII_MASKING=1`) — emails, JWTs, bearer tokens, `secret=` query params, and sensitive `extra` keys. SQL echo is off by default (`SQL_ECHO=0`, decoupled from `DEBUG`) because `%r`-rendered bound params can't be scrubbed at record-creation time.
- **Type hints**: full coverage required (`X | None`, `list[...]`).
- **Media files are write-once with unique names**: files under `/snapshots`, `/clips`, `/camera-previews`, `/floor-plans`, `/company-logos`, `/tenant-sounds` use uuid-suffixed filenames and are never overwritten in place — nginx proxy-caches them and browsers cache them as `immutable` (see `frontend/nginx.conf`). To "replace" a media file, write a new filename and update the URL; never reuse an existing name.
- **Media storage backend**: `app/services/media_storage.py` / `get_media_storage()` — `MEDIA_STORAGE_BACKEND=local|s3`. DB stores **stable** `/prefix/filename`; `resolve_media_url` for S3 presigned GETs. **Rewired:** API (logos/avatars/sounds/floor plans/previews) + worker snapshots/clips via `worker/worker_media.py`. Migrate tooling: `scripts/migrate_media_to_s3.py` + `--profile media-s3` MinIO (runbook: `docs/media-storage-s3.md`). Separate from outbound `INTEGRATION_S3_*`.
- **VRAM admission**: `VRAM_ADMISSION_MIN_MB` (0 = off). Workers publish `cuda_free_mb` on heartbeat; `start_pipeline` rejects when every fresh CUDA worker is below the threshold.

### Frontend

- **Standalone components only** (`standalone: true`); use Signals (`signal`/`computed`/`inject`), not constructor DI or zone.js.
- **Cross-feature imports**: use path aliases `@app/core/*`, `@app/shared/*` and your **own** feature's `@app/features/<self>/*` (defined in `tsconfig.base.json`). Parent-relative (`../`) imports and imports from *other* features are ESLint errors; the tolerated legacy cross-feature imports live in the `CROSS_FEATURE_DEBT` list in `apps/frontend/eslint.config.js` — burn one down by moving the component to `@app/shared` and deleting its line.
- **HTTP cache interceptor**: `core/interceptors/cache.interceptor.ts` caches every GET for 60s and **auto-evicts the `/api/v1/<resource>` family on any successful mutation**. If a feature mutates resource B via an endpoint under resource A, call `evictHttpCache('/api/v1/<b>')` explicitly (or `BYPASS_CACHE` for always-fresh reads). Never work around staleness with manual reload hacks.
- **i18n is mandatory**: every user-visible string goes through `{{ 'KEY' | translate }}` or `.instant('KEY')`. Never hardcode text. All keys must exist in both `en.json` and `th.json` with identical key sets.
- **Material 3**: dialogs use host class `ivap-m3-native`; Cancel buttons use `mat-stroked-button`; layout uses `ivap-app-shell` / `.ivap-panel`.
- **Theme / design tokens** — the app is a "Command HUD" (industrial-safety/SOC): graphite surfaces + a single **safety-amber** signal (deep amber in light mode for AA), flat panels, 1px hairlines, sharp corners, no glass/glow. All of it lives in CSS custom properties — palette in `styles.scss` (`:root` dark + `:root[data-theme='light']`), primitives (radius/shadow/mono/focus) in `app/core/theme/tokens.scss`, Material mapping in `material-theme.scss` (`--mat-sys-*` follow the same vars). **Re-theme by changing tokens, not components** — the legacy `--accent-cyan` token now carries amber, so components that reference it re-skin for free. `html.ivap-brand-motion` (`shared/styles/brand-motion.scss`) governs the aurora backdrop (strength/orb/grid) — kept flat (glow off, faint grid only). Landing "monitor" cards force a solid graphite bg + local light text tokens so they stay dark in both themes.
- **Form fields**: filter/toolbar inputs use `IvapFormFieldDirective` (`ivapField="form"|"toolbar"`) on `mat-form-field` directly. Global `--ring-focus` in `tokens.scss` excludes Material field inputs (avoid double border with notched outline); do not set filled background on all `.mdc-text-field` in `styles.scss` — see `docs/frontend-ui-chrome.md` § Form fields.
- **Settings page pattern**: `features/settings/settings-page.service.ts` holds the signal store (`settings`, form state, `saveXxx()`, `canDeactivate()`); each tab is a thin child route component injecting this service.
- **Browser camera (`getUserMedia`)**: only works on secure contexts (`https://` or `http://localhost`). For LAN mobile testing, use `scripts/setup-https-cert.ps1` (mkcert) + `docker-compose.https.yml`.
- **State**: NgRx SignalStore (`@ngrx/signals`) — see `AlarmStore`, `CompanyStore`, `PipelineStore` for patterns.
- **HttpClient uses the fetch backend** (`withFetch()` in `app.config.ts`) — do not rely on XHR-only features such as `reportProgress` upload progress events.

## Database

PostgreSQL 16 + pgvector. Numbered Alembic migrations; current head is `044_geo_coordinates`.

**Row-Level Security (RLS)**: every table with a `company_id` column carries the `ivap_tenant_isolation` policy (FORCE). `get_current_user` pins each authenticated tenant request to its company via a transaction-local GUC (`app.current_company_id`); background workers/superadmin requests leave it unset and see everything. The runtime DB role (`ivap_app`, created by `deploy/postgres-init/`) must stay **non-superuser** or RLS is silently bypassed; migrations (db-init) run as the owner role. New tenant tables need the same policy in their migration — copy from `042_tenant_rls.py`.

Key design points:
- `events` table is range-partitioned by `created_at` (monthly); `events_heatmap_daily` is a materialized view refreshed every 5 min.
- Face embeddings stored as 512-dim pgvector columns with ivfflat indexes.
- PgBouncer sits in front of Postgres; `DATABASE_URL` points to `pgbouncer:5432` in Compose.

## CI Gates

All must pass before merge:
- `ruff check app/` (backend lint)
- `pytest --cov-fail-under=55` (backend coverage — ratchet toward ~75) · `python scripts/check_tenant_company_id.py` · `promtool check rules`
- `npm run i18n:check` (i18n key parity)
- `npx nx affected -t lint` (ESLint — errors are blocking)
- `npx nx build frontend --configuration production` (prod build)
- `npx nx test frontend --watch=false` (Vitest coverage thresholds)
- `render-smoke.spec.ts` Playwright test against the production nginx image
- `helm lint` + template render
- Security: pip-audit, npm audit, gitleaks, Trivy filesystem scan

## Observability

- SLOs + multiwindow burn-rate alerts: `docs/slo.md` + `prometheus/alert.rules.yml` (groups `ivap-slo-*`); Grafana dashboards provision from `monitoring/grafana/dashboards/` (folder IVAP, reload ≤30s).
- **Metric label gotcha**: the FastAPI instrumentator labels responses `status="5xx"` (pre-bucketed), NOT `status_code=~"5.."`. Always validate new PromQL against live Prometheus (`curl localhost:9090/api/v1/query`) — a wrong selector matches zero series silently. Wrap `sum(rate(...))` numerators with `or vector(0)` in recording rules so zero-error periods record 0 instead of an absent series.
- Worker metrics (`backend/worker/metrics.py`, port 9100): per-pipeline gauges/counters are flushed from the runner's heartbeat loop — never add metric calls inside the hot frame loop. Frames are counted per stage (`ai_vision_pipeline_frames_total{pipeline_id, stage="read"|"ai"}`) so the read↔ai gap is the frame-drop signal. Per-pipeline health rules live in `prometheus/alert.rules.yml` — recording group `ivap-pipeline-recording` (`pipeline:frame_drop_ratio:5m`, `pipeline:inference_latency:p95_5m`, read/ai fps) + alert group `ivap-pipeline` (`PipelineFrameDropHigh`, `InferenceLatencyHigh`); plus `PipelineLowFps`/`PipelineReconnectStorm` in `ivap-worker`. Dashboard: `monitoring/grafana/dashboards/ai-inference.json`. **Validate new PromQL against live Prometheus** (`curl localhost:9090/api/v1/query`) and `promtool check rules` before committing.
- API-side custom metrics register on the **default** Prometheus registry so the FastAPI instrumentator exposes them on `/metrics` (e.g. `ai_vision_event_e2e_latency_seconds`, `ai_vision_events_stream_length` / `_pending` in `event_consumer.py`, `ai_vision_pipeline_auto_resume_total` in `pipeline_health_service.py`). Event e2e latency = worker `timestamp` → API deliver; measured on live consume paths only, DLQ replays excluded (`measure_latency=False`). Stream backlog alerts: `EventsStreamBacklogHigh` / `EventsStreamPendingHigh` in `prometheus/alert.rules.yml`.

## Optional Services (feature flags)

| Flag | Default | Enables |
|------|---------|---------|
| `ENABLE_KAFKA_BROKER` | `0` | Kafka KRaft (event streaming, Schema Registry) |
| `ENABLE_CLICKHOUSE_ANALYTICS` | `0` | ClickHouse OLAP for 7+ day queries |
| `INFERENCE_BACKEND=triton` | `local` | NVIDIA Triton gRPC — YOLO allowlist (`TRITON_YOLO_WEIGHTS`) + InsightFace recognition; profile `triton`, image `25.02-py3` |
| `ENABLE_HW_DECODE` | `1` (GPU compose; `0` on worker-cpu) | PyAV + NVDEC hardware RTSP decode |
| `ENABLE_MEDIAMTX_PUBLISH` | `0` | Worker → MediaMTX WebRTC/WHEP stream |
| `ENABLE_DATA_INTEGRATION` | `1` | Outbound webhooks/Kafka/S3 delivery |
| `ENABLE_RBAC_AUTH` | `1` | Role-based access control |
| `ENABLE_SSO_LOGIN` | `0` | OIDC SSO |
| `OTEL_ENABLED` | `0` | OpenTelemetry tracing (Jaeger) |
