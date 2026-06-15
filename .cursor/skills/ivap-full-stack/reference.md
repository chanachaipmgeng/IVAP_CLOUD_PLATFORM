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
| `frontend/src/tailwind.css` | Tailwind v4 + **`icon-tile`** / **`brand-mark`** / **`stat-card-icon`** (mat-icon centering in fixed boxes) |
| `frontend/src/app/shared/styles/page-glass.scss` | KPI accent lines (`kpi-accent-card--*`), nested `.ivap-panel`, light table readability |
| `frontend/src/app/shared/styles/brand-motion.scss` | Hybrid motion — KPI/toast glow, aurora orbs, auth/landing scan (`html.ivap-brand-motion`) |
| `frontend/src/app/shared/styles/material-alignment.scss` | Toolbars 40px, **`.ivap-toggle-group`** theme + M3 checkbox padding reset |
| `frontend/src/app/core/dialog/app-dialog-defaults.ts` | **`APP_M3_DIALOG_DEFAULTS`**, **`APP_M3_SNACKBAR_DEFAULTS`**, **`APP_M3_TOASTR_DEFAULTS`** |
| `frontend/src/app/shared/components/view-toggle/` | **`app-view-toggle`** + **`view-toggle.presets.ts`** |
| `docs/frontend-ui-chrome.md` | M3 app shell, hybrid brand motion, `.ivap-panel`, toolbars, dialogs/snackbars/toasts |
| `docker-compose.yml` | api, worker, training-worker, postgres, redis, … |

## Local services (AGENTS.md)

| Service | Port | Command |
|---------|------|---------|
| PostgreSQL | 5432 | `docker start postgres` |
| Redis | 6379 | `docker start redis` |
| API | 8000 | `uvicorn app.main:app --reload` in `backend/` |
| Frontend | 4200 | `npx ng serve` in `frontend/` |

Dirs for local API: `/app/snapshots`, `/app/clips`, `/app/playground`, `/app/camera-previews` (or project-equivalent paths from `.env`).

## UI chrome (M3 app shell + hybrid brand motion)

- **Theme:** `ThemeService` → `data-theme` on `<html>`; tokens in `frontend/src/styles.scss`; M3 bridge in `app/core/theme/material-theme.scss`.
- **App shell:** `.ivap-app-shell` on tenant/superadmin layout root — opaque **`--mat-sys-surface-container*`**; floating overlays **`--ivap-mat-overlay-surface`**.
- **Hybrid motion:** `app.ts` → **`document.documentElement.classList.add('ivap-brand-motion')`**; styles in **`shared/styles/brand-motion.scss`** (M3 surfaces unchanged; glow/scan/aurora decorative).
- **M3 tokens:** `--ivap-m3-shape-*`, `--ivap-m3-elevation-*`, `--ivap-m3-type-*`, `--ivap-m3-motion-*`, `--ivap-m3-icon-*` (`tokens.scss`); SCSS mixin **`ivap-m3-transition`** in `material-theme.scss`.
- **Panel:** **`.ivap-panel`** — one opaque section shell per block (not stacked `glass-panel-strong` + `page-panel`).
- **KPI:** **`app-statistics-card`** — `kpi-accent-card` + **`--mat-sys-surface-container`**; **`--kpi-glow`** hover when brand-motion active.
- **Toolbars:** `.ivap-filter-toolbar`, `.ivap-page-toolbar`, `.ivap-table-toolbar` — `material-alignment.scss`.
- **Buttons (app shell):** `mat-flat-button color="primary"` / `mat-stroked-button` (cancel); dialogs **`APP_M3_DIALOG_DEFAULTS`** + dialog **`ivap-m3-native`** host; MatSnackBar **`APP_M3_SNACKBAR_DEFAULTS`**; toastr **`APP_M3_TOASTR_DEFAULTS`**. Avatars: **`ivap-avatar-initial`** / **`ivap-icon-tile-accent`**. Do **not** add **`btn-cyber-*`** in new UI.
- **Borders (app shell):** `border` + **`--mat-sys-outline-variant`** — not **`cyber-border`** / **`neon-border`**.
- **Aurora:** `app-aurora-backdrop tone="m3"`; orbs + grid under **`html.ivap-brand-motion`** (`aurora-backdrop.component.scss`).
- **View switch:** `app-view-toggle` — presets `IVAP_VIEW_LIST_GRID`, `IVAP_VIEW_TABLE_GRID`, `IVAP_VIEW_CARDS_TABLE`, `IVAP_VIEW_CARDS_TABLE_DATASET`, `IVAP_VIEW_CARDS_TABLE_TRAINING`, `IVAP_VIDEO_WALL_*`.
- **Toggle colors:** `--toggle-track-bg`, `--toggle-segment-checked-fg`, … (opaque track; both themes).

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

Defaults: **`target_fps=12`**, **`ai_fps=6`**, **`bbox_overlay=true`** (forced in validation — no UI toggle), **`stream_jpeg_quality=72`**. Duplicate/create normalizes `bbox_overlay: true` in `ai_config`.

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

## Camera stream lifecycle

```
PUT /cameras/{id} (stream_url or is_active change)
  → stop_running_pipelines_for_camera (Redis stop task)
  → CameraResponse.pipelines_stopped

GET /cameras/{id}/ping
  → check_stream_reachability (RTSP DESCRIBE / HTTP HEAD)
  → { online, latency_ms, check, error? }

Grid thumbnail: cameras.preview_image_url → /camera-previews/ (volume camera_previews)
Cameras list → /app/pipelines?camera_id= (filtered list + chip; ROI only in pipeline dialog)
GET /pipelines?camera_id= — server-side filter (vision_service.list_pipelines)
Legacy: ?camera_id=&openRoi=1 still opens pipeline dialog with focusRoi
Live test: CameraPreviewDialog → worker camera_preview session (separate from pipeline URL cache)
Pipeline start: vision_service enqueues camera_stream_url once — restart after camera URL change
```

## Pipeline list UX (`/app/pipelines`)

```
Cameras chip → /app/pipelines?camera_id=
  → banner (ping, add pipeline, clear filter)
  → list filtered server-side (GET /pipelines?camera_id=)

List features (PipelineListComponent):
  summary stat chips (click filter) | table/grid | bulk select + select-all-matching (500 cap)
  POST bulk-* (100/chunk) | duplicate → edit dialog | export CSV + Excel (500 cap)
  SavedViewsBar page_key=pipelines | crop_free → PipelineDialog focusRoi | mat-menu ⋮ actions

ROI backdrop chain (PipelineDialogComponent step 3):
  1. cameras.preview_image_url (auto)
  2. worker preview WS frame (captureCameraFrame)
  3. browser getUserMedia (protocol=browser)
  4. grid + hint if none

API (pipelines.py):
  GET  /pipelines              → { items, total, summary }
  POST /pipelines/bulk-{start|stop|delete}  → { ok, failed, errors[] }
  POST /pipelines/{id}/duplicate            → new stopped row (201)
  GET  /pipelines/health/batch?ids=         → batch worker heartbeat

Frontend helpers:
  pipeline-config-ui.ts | pipeline-grid-live-thumb.component.ts
  PipelineService.listPaged | bulkStart/Stop/Delete | duplicate
  ExportService.exportToCsv | exportToExcel
  SavedViewsBarComponent (page_key pipelines | cameras)

Tests: backend/tests/test_pipelines.py, test_pipelines_bulk.py, test_enterprise_rbac_auth.py
Docs (TH): docs/ไปป์ไลน์-UX-และ-ROI.md
Rules: .cursor/rules/angular-frontend.mdc § Pipelines page
```

## Settings (tenant UI)

```
Routing
  app.routes.ts → loadChildren settings.routes.ts
  SettingsLayoutComponent + canDeactivate UnsavedChangesGuard
  '' → redirect notifications

Shell
  settings-layout.component.* — page header + progress + left app-settings-nav + outlet
  settings-page.service.ts — shared forms, RBAC flags, save/test API keys
  settings-nav.component.* — rail items filtered by canManageApiKeys / canWorkerReload / …
  settings.guards.ts — settingsPermissionGuard, settingsIntegrationGuard

Section components (lazy)
  settings-notifications | settings-ai | settings-security | settings-worker
  settings-enterprise | settings-api-keys | settings-data-exports
  settings-delivery-logs | settings-integration

Panels (embedded in section components)
  enterprise-admin-panel | data-exports-panel | notification-logs-panel
  integration-routing-panel | worker-model-reload-panel (shared)

Chrome
  docs/frontend-ui-chrome.md § Settings navigation
  ivap-section-rail + ivap-section-shell; settings-section-header on each section
```

## Live hub

```
Routing
  app.routes.ts → loadChildren live.routes.ts
  LiveLayoutComponent; default redirect overview
  overview → live-hub | wall → video-wall | playback → playback component
  :pipelineId → live-stream (static segments registered first)

Sidebar (tenant)
  GROUP_LIVE_PLAYBACK: Pipelines | Live monitor | Events
  isNavItemActive: /app/live/{uuid} → Pipelines; overview|wall|playback → Live monitor
  core/utils/live-route-url.ts

Stream page
  route data: hideHubHeader, liveStreamLayout
  app-media-player; browser ingest strip; LIVE_VIEW.FULLSCREEN i18n
  injectRouteAnimationState (tenant layout)

Legacy
  /app/video-wall → live/wall
  /app/playback → live/playback
```

## Cameras hub

```
Routing
  app.routes.ts → loadChildren cameras.routes.ts
  CamerasLayoutComponent; default list
  list → camera-list | health → camera-health
  ingest/:feedId → browser-camera-ingest (no hub chrome)

Chrome: app-cameras-nav + ivap-section-rail
```

## Superadmin operations hub

```
superadminOpsChild(path, loadComponent) in app.routes.ts
SuperadminOpsLayoutComponent + app-superadmin-ops-nav
URLs unchanged: /superadmin/observability | logs | audit-logs | feature-flags
Sidebar: single Operations entry
```

## Settings enterprise panels

```
/app/settings/data-exports — SettingsDataExportsComponent
  app-data-exports-panel → GET/POST /enterprise/export-jobs
  i18n DATA_EXPORTS.* + SETTINGS.DATA_EXPORTS_TAB

/app/settings/delivery-logs — SettingsDeliveryLogsComponent
  app-notification-logs-panel → GET /enterprise/notification-deliveries
  i18n NOTIFICATION_LOGS.* + SETTINGS.DELIVERY_LOGS_TAB
  channels: line|webhook|email|telegram|discord · status: success|failed|skipped

/app/settings/enterprise — SettingsEnterpriseComponent
  app-enterprise-admin-panel → /enterprise/rbac/*
```

## Data integration (current implementation)

```
Feature flag
  ENABLE_DATA_INTEGRATION default ON (1), configurable in .env
  Runtime check: GET /system/features -> data_integration

Settings route
  /app/settings/integration — SettingsIntegrationComponent
  SETTINGS.INTEGRATION_TAB · app-integration-routing-panel

Endpoints
  GET/POST/PATCH/DELETE /enterprise/integrations
  GET  /enterprise/integrations/{id}
  POST /enterprise/integrations/{id}/preview
  POST /enterprise/integrations/{id}/test-send
  GET  /enterprise/integrations/deliveries?integration_id=&status=&limit=
  POST /enterprise/integrations/deliveries/{delivery_id}/retry
  POST /enterprise/integrations/deliveries/retry-bulk

Transports + media (Phases 5–6)
  transport_type: http_webhook | kafka_topic (kafka_broker flag)
  media_delivery_mode: url | http_multipart | s3_presigned (integration_s3_media flag)
  integration_transports.py + integration_media.py
  prepare_outbound_media() before send in worker + test-send

Routing/filtering
  endpoint.event_filter supports pipeline_ids + event_types + severities
  event_consumer schedules deliveries after event persistence

Delivery logs UX
  destination/status filters, per-row retry, filtered bulk retry
  bulk retry uses ConfirmDialogComponent
  disabled bulk retry with tooltip when no failed/dead_letter rows
  retryable summary counter (retryable / total) with warning tone

Form extras
  visual field mapper (mapped_v1), batch toggle, computed fields, redact paths
  transport selector, media delivery mode, Kafka partition key path
  severities filter, timeout/max_attempts/backoff
  custom_headers JSON (non-Kafka), preview canonical + outbound payloads

SSRF guard
  integration_url_guard on http_webhook URLs; validate_endpoint_target for kafka topics

Tests
  test_enterprise_integrations.py, test_integration_service.py, test_integration_media.py
  test_enterprise_phases.py (data_integration, integration_s3_media flags)
```

## Media retention (worker)

```
worker/retention_policy.py — loop every 6h when DATA_RETENTION_DAYS > 0
Per tenant: delete events/recordings rows; strip snapshot/clip URLs + files
Orphan sweep: SNAPSHOTS_DIR, CLIPS_DIR, PLAYGROUND_DIR, EXPORTS_DIR
Orphan-only: CAMERA_STREAMS_DIR/{company_id}/, FLOOR_PLAN_DIR
Policy keys: company_settings.retention_policy JSON (see enterprise-schema-migration P1)
Tests: backend/tests/test_retention_policy.py
```

## Related skills in this repo

- `.cursor/skills/enterprise-platform/` — flags, adapters, migrations, versioning
- `.cursor/skills/ai-studio-gpu-training/` — CUDA OOM, resume, smoke script
