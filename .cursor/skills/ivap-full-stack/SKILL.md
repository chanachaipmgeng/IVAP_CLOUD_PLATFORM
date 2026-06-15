---
name: ivap-full-stack
description: Runs end-to-end IVAP feature work across FastAPI, GPU workers, and Angular 21. Use when adding or fixing a user-facing capability that touches API + UI, when wiring Redis/Kafka events, training or AI Studio flows, pipeline/camera changes, RBAC/custom roles/Settings Enterprise, SaaS PPE go-live (tenant provision, pipeline presets, onboarding), Plan Hub Kanban, Product Hub HTML (screen snapshots, SCREENS purpose/usage), Angular pages, REST endpoints, WebSocket events, or when the user asks for a full-stack implementation or review on this repo (IVAP, AI_VISION).
disable-model-invocation: false
---

# IVAP Full-Stack Workflow

Multi-tenant CCTV analytics: **FastAPI** (`backend/app/`), **inference/training workers** (`backend/worker/`), **Angular 21 zoneless** (`frontend/`). Stack overview: `.cursor/rules/project-overview.mdc`.

## When to use this skill

- New or changed **REST endpoint** with **UI** (list, dialog, detail page).
- **Worker behavior** that surfaces in the app (events, pipeline status, training progress, playground).
- Bug that spans layers (API returns data UI does not show, WS vs HTTP mismatch).

For narrow scopes, use sibling skills instead:

| Scope | Skill / rule |
|-------|----------------|
| Feature flags, adapters, migrations | `enterprise-platform` |
| Training CUDA OOM / resume | `ai-studio-gpu-training` |
| **SaaS PPE go-live / ลูกค้าแรก** | § SaaS PPE Go-live below + `saas-ppe-go-live.mdc` + `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md` |
| **Product Hub / นำเสนอหน้าจอ** | § Product Hub below + `product-hub.mdc` |
| Angular-only patterns | `angular-frontend-core.mdc`, `angular-frontend.mdc` |
| API route style | `api-endpoints.mdc` |

## Pre-flight checklist

Copy and track:

```
- [ ] Tenant scope: every query filters company_id (or JOIN cameras.company_id)
- [ ] Touched layers identified: schema / service / endpoint / worker / frontend
- [ ] i18n: en.json + th.json if user-visible strings added
- [ ] No window.confirm — ConfirmDialogComponent
- [ ] Feature flag? → system_features + compose api+worker + SystemFeaturesService
- [ ] Fixed-box `mat-icon`? → wrap with `icon-tile` / `brand-mark` from `tailwind.css` (see `angular-frontend-core.mdc`)
- [ ] List/table page chrome? → `.ivap-panel` + toolbars; view mode → `app-view-toggle` (see `docs/frontend-ui-chrome.md`)
- [ ] Paginated list? → `app-ivap-paginator` (not raw `mat-paginator`); `PAGINATOR.*` i18n if new copy; presets from `ivap-paginator.constants.ts`
- [ ] Filter/search/select? → `mat-form-field ivapField="toolbar"` in `.ivap-filter-toolbar`; `[ivapFieldWidth]` from `ivap-form-field.constants.ts`
- [ ] Settings section? → child route in `settings.routes.ts` + `settings-nav` item + `SettingsPageService` (no `mat-tab-group`)
- [ ] Hub page (Live / Cameras / AI Studio / Settings / Superadmin ops)? → `loadChildren` + layout + `ivap-section-rail` (no duplicate rail SCSS in feature folder)
- [ ] Pipeline live stream `/app/live/:id`? → sidebar highlights Pipelines (`live-route-url.ts`); hub rail hidden on stream route
- [ ] Data Integration touched? → keep `ENABLE_DATA_INTEGRATION` default ON and configurable via `.env`
- [ ] SaaS PPE go-live? → read `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md`; sync Plan Hub `docs/plan-hub/ivap-plan-kanban.html`
- [ ] หน้า/route ใหม่ที่ลูกค้าเห็น? → อัปเดต `SCREENS` ใน Product Hub + `capture.mjs` + รัน `capture-product-hub-screenshots.ps1`
```

## Product Hub checklist

HTML รวมภาพรวมระบบและ snapshot — rule **`product-hub.mdc`**

```
- [ ] แก้รายการหน้าจอที่ `SCREENS` ใน docs/product-hub/ivap-product-overview.html เท่านั้น (id, title, route, purpose, usage[], desc)
- [ ] route ตรง docs/อ้างอิง-หน้า-Frontend-และโครงสร้าง.md
- [ ] เพิ่มหน้าใหม่ → เพิ่มแถวใน scripts/product-hub-screenshots/capture.mjs (TENANT_SCREENS / SUPER_SCREENS)
- [ ] รัน .\scripts\capture-product-hub-screenshots.ps1 (ต้องมี FE :4200 + API :8000 + seed)
- [ ] รีเฟรช ivap-product-overview.html — ตรวจ hover preview (วัตถุประสงค์ + การใช้งาน)
- [ ] อย่า duplicate คำอธิบายหน้าจอใน markdown อื่น — อ้างอิง Product Hub แทน
```

| ไฟล์ | คำอธิบาย |
|------|----------|
| `docs/product-hub/ivap-product-overview.html` | หน้าหลัก |
| `docs/plan-hub/ivap-plan-kanban.html` | Kanban งาน (คนละจุดประสงค์กับ Product Hub) |

## SaaS PPE Go-live checklist

เมื่อเตรียม **ลูกค้าเจ้าแรก** (ขาย SaaS PPE ประเทศไทย) หรือ implement แผน go-live — อ่าน **`docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md`** และ rule **`saas-ppe-go-live.mdc`**. ติดตามงานใน **Plan Hub**: `docs/plan-hub/ivap-plan-kanban.html`.

```
- [ ] Plan Hub: การ์ดงานตรงกับ Phase ที่ทำ; ย้ายคอลัมน์เมื่อเสร็จ
- [ ] platform_models catalog — yolov8n + ivap_th_ppe_core_v1 (paths บน models_store)
- [ ] tenant_provision_service — เรียกจาก create_company + script provision_tenant_ppe.py
- [ ] Pipeline preset — th_ppe_core.json + GET /pipelines/presets + POST /pipelines/from-preset
- [ ] Cascade template: person_detection + yolov8n → safety_helmet + PPE model; event_labels no_helmet/no_vest
- [ ] Platform model health — ตรวจ .pt บน disk ก่อน start pipeline
- [ ] Onboarding UX — สร้างจากแม่แบบ, setup checklist (optional nav ppe_starter)
- [ ] ไม่เปิด Kafka/ClickHouse/Triton เพื่อ marketing ลูกค้าแรก (ดู checklist §A4)
- [ ] Tests: test_tenant_provision, test_pipeline_presets (เมื่อเพิ่ม API)
- [ ] Go-live smoke: docs/checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md
- [ ] เทรนโมเดล: docs/แนวทางเทรนโมเดล-SaaS-PPE.md + promote จาก AI Studio
```

**อย่าพึ่ง duplicate_pipeline แทน preset** — duplicate คัดลอก config เดิม; preset resolve model paths + ค่าเริ่มต้น alerts ให้ tenant ใหม่

**ช่องว่างที่รู้แล้ว:** `create_global_ai_model` ไม่ส่ง `company_id` → ไม่ครอบบริษัทใหม่อัตโนมัติ — ต้อง provision ต่อ tenant

## Standard implementation order

### 1. Backend contract

1. **Pydantic schema** — `backend/app/schemas/` (`Field(..., description=...)`).
2. **Service** — `backend/app/services/` (async, `company_id` on all reads/writes).
3. **Router** — `backend/app/api/v1/endpoints/`, register in `app/api/v1/api.py`.
4. **Response enrichment** — If UI needs labels (e.g. dataset name), resolve in service (bulk query), not only ORM lazy loads:

```python
async def training_job_responses(db, jobs: list[TrainingJob]) -> list[TrainingJobResponse]:
    # SELECT names by dataset_id / version_id, then build_training_job_response(...)
```

5. **Tests** — `backend/tests/test_<area>.py` (SQLite in-memory; assert safe defaults for flags in `test_enterprise_phases.py` when adding flags).

### 2. Worker (only if needed)

- **Never** `if model_type == ...` in `pipeline_runner` — use `worker/adapters/` + `custom_logic/`.
- Events: Redis `ai_vision:events` (+ optional Kafka mirror); pipeline status on `ai_vision:pipeline_status`.
- **Live stream path:** worker publish **`ai_vision:stream:{pid}`** (JPEG) ก่อน AI; metadata **`ai_vision:stream_meta:{pid}`** เมื่อ `bbox_overlay` + AI frame; inference/event ใน **`asyncio.create_task(_run_ai_pass)`**.
- Env flags: mirror in **both** `api` and `worker` in `docker-compose.yml`.

### 3. Frontend

1. **Model** — `frontend/src/app/core/models/`.
2. **Service** — `frontend/src/app/core/services/` (extends patterns in `base-crud.service.ts` where applicable).
3. **Feature UI** — standalone component, `signal()` / `computed()`, `@if` / `@for`.
4. **Lists** — skeleton → empty-state → table → **`app-ivap-paginator`** (`panel` below grid, `bar` under `mat-table`); poll or WS only when necessary.
5. **Related labels** — `forkJoin` + id map when API might omit denormalized fields (legacy rows).
6. **Theme** — `var(--*)` tokens (dark + light via `ThemeService`); charts via `ChartThemeService` + `themeEpoch`.
7. **UI chrome** — **`.ivap-app-shell`** + M3 Material defaults; section shells **`.ivap-panel`**; filters **`.ivap-filter-toolbar`** + **`ivapField="toolbar"`**; **`app-view-toggle`**, **`app-ivap-paginator`**, **`ivap-toggle-group`**; KPI **`app-kpi-grid` + `app-statistics-card`**; dialogs/snackbars/toasts → **`APP_M3_*`** constants in **`app-dialog-defaults.ts`**; hybrid motion **`html.ivap-brand-motion`** + **`brand-motion.scss`**. See **`docs/frontend-ui-chrome.md`** § M3 component standards + § Hybrid brand motion.
8. **Media** — `resolveApiMediaUrl()` for `/snapshots`, `/clips`, `/playground`.
9. **Icons in tiles** — KPI / empty / overlay / card header: `<span class="icon-tile icon-tile--{size}">` (or `brand-mark--{sm|md|lg}` for gradient logos) **around** `<mat-icon>`, not on it; pick size from box (`w-8`→`--sm`, `w-10`→`--md`, `w-12`→`--lg`, `w-16`→`--2xl`). Skip for button-inline icons and `mat-icon-button`.

### 4. Verify locally

```bash
# Backend
cd backend && source .venv/bin/activate  # or Windows venv
pytest -q path/to/test_file.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Frontend
cd frontend && npx ng build
npx ng serve --host 0.0.0.0 --port 4200
```

Dev: frontend `environment.ts` uses `/api/v1` + `proxy.conf.json` → `:8000`. Both processes must run for full UI flows.

## Layer-specific gotchas

| Layer | Gotcha |
|-------|--------|
| API | `Depends(get_db)` async session; superadmin uses `?company_id=` |
| Worker | GPU optional for API/UI dev; training needs `training-worker` |
| Frontend | Zoneless: async callbacks must `.set()` signals |
| WS | Live stream / events via `WebSocketService`; browser cameras use ingest WS + **`BrowserIngestCoordinatorService`** |
| Live overlay | `bbox_overlay` **always ON** (validation + start); `SystemFeaturesService.clientBboxOverlay()`; ห้าม worker bake boxes; legacy pipeline → Stop→Start (banner `OVERLAY_RESTART_*`) |
| Multi-pipeline same camera | Live แสดง banner `LIVE_VIEW.SIBLING_*`; หยุด pipeline ซ้ำบนกล้องเดียวกัน |
| DB | Alembic head **`036_integration_media_delivery`**; new migration `NNN_<name>.py` (revision ≤ 32 chars) |

## Anti-patterns (full-stack)

- UI reads feature behavior from `environment.ts` instead of `SystemFeaturesService`.
- Endpoint returns only UUIDs when the list page needs human names (add fields or bulk enrichment).
- Frontend hardcodes model types or algorithm lists (use API services).
- Changing `AIModel.file_path` without `record_version_row` / version table dual-write.
- Enabling client overlay while worker bakes OpenCV boxes into the JPEG stream (legacy pipeline — restart once).
- Running **two pipelines** on the same browser camera without warning the operator (use sibling banner + stop extras).
- Treating **`Camera.is_active`** badge (admin enable) as TCP/stream connectivity — ping is separate (`GET /cameras/{id}/ping`).
- Editing **`stream_url`** without telling the operator that **running pipelines keep the old URL** until stopped — `update_camera` auto-stops them; UI shows `pipelines_stopped` toast.
- **`mat-icon` with only `!text-*` or mismatched `!w-*`/`!h-*`** inside fixed flex squares — use **`icon-tile`** / **`brand-mark`** (`frontend/src/tailwind.css`); never `@apply icon-tile` in component SCSS.
- **New list page** with opaque `var(--bg-card)` panels or duplicate `glass-panel-strong page-panel` — use **`.ivap-panel`** once per section.
- **Raw `mat-button-toggle-group`** for cards/table/grid icons — use **`app-view-toggle`**; filter chips need **`ivap-toggle-group`** for theme colors.
- **Raw `mat-paginator`** on feature pages — use **`app-ivap-paginator`** (`variant` `panel` | `bar` | `inline`); client tables wire `matPaginator()` from template ref.
- **Raw `mat-form-field`** on list filters without **`ivapField`** — use **`ivapField="toolbar"`** inside **`.ivap-filter-toolbar`**; shared width constants via `[ivapFieldWidth]`, not ad-hoc `dense-field` strings. Do **not** wrap controls in `<app-ivap-form-field>` (breaks Material).
- **`mat-button`** for dialog cancel/close in app shell — use **`mat-stroked-button`**.
- **`cyber-border`**, **`cyber-toast`**, **`btn-cyber-*`**, or inline **`linear-gradient`** on app-shell action buttons — use M3 tokens + **`mat-flat-button color="primary"`**; motion/glow only via **`brand-motion.scss`** under **`html.ivap-brand-motion`**.

## UI chrome checklist

When touching tenant list pages, filters, or Material components:

```
- [ ] Renders under `.ivap-app-shell` — use M3 Material defaults (no feature `.mat-mdc-*` overrides)
- [ ] Outer section/table wrapper: `.ivap-panel` (not glass-panel-strong + page-panel stacked)
- [ ] KPI row: `app-kpi-grid` + `app-statistics-card` (opaque kpi-accent-card — not hand-rolled mat-card)
- [ ] Filter row: `.ivap-filter-toolbar` + `mat-form-field ivapField="toolbar"` + `IvapFormFieldDirective`
- [ ] Header actions: `.ivap-page-toolbar`; icon actions → `mat-icon-button` (not btn-cyber-*)
- [ ] View mode: `app-view-toggle` + preset; text toggles → `ivap-toggle-group` (opaque track)
- [ ] Dialogs: `{ ...APP_M3_DIALOG_DEFAULTS, data }`; dialog component **`host: ivap-m3-native`**; cancel → **`mat-stroked-button`**
- [ ] No `cyber-border` / `cyber-toast` / gradient action buttons / new `btn-cyber-*` in app shell
- [ ] MatSnackBar → `{ ...APP_M3_SNACKBAR_DEFAULTS, duration: … }`; toasts → global **`APP_M3_TOASTR_DEFAULTS`** (`m3-toast`)
- [ ] M3 marketing/auth: `landing-page ivap-m3-native`, auth **`auth-form-card`** + **`auth-feature-panel ivap-m3-native`**; worker panel M3 table borders inside **`ivap-panel`**
- [ ] Brand motion: do not remove **`ivap-brand-motion`** from `<html>` without product approval; extend **`brand-motion.scss`** for new glow/scan — not glass blur on panels
- [ ] Table initials / hub icons → `ivap-avatar-initial` / `ivap-icon-tile-accent` (not gradient)
- [ ] Server paginator: `app-ivap-paginator` + presets from `ivap-paginator.constants.ts`
- [ ] Colors: `var(--mat-sys-*)` / `var(--ivap-m3-*)` — no hardcoded dark rgba in components
- [ ] Light theme spot-check (`data-theme=light`)
- [ ] Doc: `docs/frontend-ui-chrome.md` if adding new surface patterns
```

## Form fields (`IvapFormFieldDirective`)

Use the **directive on `mat-form-field`**, not a wrapper component. Material requires `matInput` / `mat-select` / etc. as **direct** children of `mat-form-field`.

```html
<div class="ivap-filter-toolbar">
  <mat-form-field ivapField="toolbar" [ivapFieldWidth]="fieldWidthSm">
    <mat-label>{{ 'KEY' | translate }}</mat-label>
    <mat-select [value]="x()" (valueChange)="x.set($event)">…</mat-select>
  </mat-form-field>
</div>
```

```typescript
import { IvapFormFieldDirective } from '…/ivap-form-field/ivap-form-field.directive';
import { IVAP_FIELD_WIDTH_FILTER_SM } from '…/ivap-form-field/ivap-form-field.constants';
// component imports: IvapFormFieldDirective, MatFormFieldModule, MatSelectModule, MatInputModule
readonly fieldWidthSm = IVAP_FIELD_WIDTH_FILTER_SM;
```

| Check | |
|-------|---|
| Toolbar filters | `ivapField="toolbar"` inside `.ivap-filter-toolbar` |
| Widths | `[ivapFieldWidth]` + constants from `ivap-form-field.constants.ts` |
| Imports | `IvapFormFieldDirective` + Material control modules (avoid duplicate `MatFormFieldModule`) |
| Anti-pattern | `<app-ivap-form-field>` — breaks control detection; use directive only |

Spec: **`docs/frontend-ui-chrome.md`** § Form fields.

## Cameras page checklist

When touching `/app/cameras`, camera CRUD, or ping/preview:

```
- [ ] is_active (admin enable) vs connectivity ping — separate badges (info vs online/offline)
- [ ] PUT /cameras/{id} returns pipelines_stopped when stream_url/protocol changes or camera disabled
- [ ] update_camera → stop_running_pipelines_for_camera; vision_service.start_pipeline rejects !camera.is_active
- [ ] GET /cameras/{id}/ping uses app/utils/stream_ping.py (RTSP DESCRIBE / HTTP HEAD), not TCP-only
- [ ] Grid: preview_image_url snapshot (resolveApiMediaUrl); live preview only in dialog/play — not embedded per card
- [ ] POST /cameras/{id}/preview-image + volume camera_previews + static /camera-previews/
- [ ] CameraDialog: is_active toggle, capture/upload snapshot (RTSP + browser via captureFrame)
- [ ] Auto-ping after list load (canPingCamera skips browser/file)
- [ ] Connectivity filter (client-side on current page from ping results)
- [ ] Pipelines chip / button → `/app/pipelines?camera_id=` (no ROI button on cameras page)
- [ ] Saved views: SavedViewsBarComponent `page_key=cameras`; permissions `cameras:read` / `cameras:write` for shared
- [ ] GET /pipelines?camera_id= filter on API + pipeline list banner chip
- [ ] i18n: ENABLED/DISABLED, STATUS_ONLINE/OFFLINE, PIPELINES_STOPPED_ON_SAVE, PIPELINE_CHIP, GO_TO_PIPELINES
```

## Pipelines page checklist

When touching `/app/pipelines`, pipeline CRUD, ROI dialog, or bulk/export:

```
- [ ] ROI / detection zone only on pipeline list + dialog — never on /app/cameras
- [ ] GET /pipelines returns summary + items/total; stat chips use summary (not page-local counts)
- [ ] ?camera_id= filter (API + banner with ping/protocol); legacy openRoi=1 → focusRoi dialog
- [ ] PipelineList: table/grid (pipeline_view_mode); empty states for no data / no match / camera filter
- [ ] Footer: app-ivap-paginator (server total from listPaged)
- [ ] Bulk: POST /pipelines/bulk-{start|stop|delete} (max 100 ids/request); frontend chunks + select-all-matching (max 500)
- [ ] Duplicate: POST /pipelines/{id}/duplicate → open PipelineDialogComponent on new row
- [ ] Export CSV + Excel: ExportService.exportToCsv / exportToExcel; fetch matching rows (max 500) with same filters as list
- [ ] Saved views: SavedViewsBarComponent `page_key=pipelines`; list/create require `pipelines:read`; shared needs `pipelines:write`
- [ ] ROI dialog: shared canvas; auto preview_image_url; rect drag + polygon vertex drag; browser capture fallback
- [ ] Grid live thumb: PipelineGridLiveThumbComponent — max 4 running WS previews per page
- [ ] i18n en.json + th.json for any new PIPELINES.* / BULK.* keys
- [ ] Tests: test_pipelines.py (summary, filters) + test_pipelines_bulk.py when adding bulk/duplicate APIs
- [ ] User-facing doc (TH): `docs/ไปป์ไลน์-UX-และ-ROI.md` when UX changes materially
```

## Live stream / browser camera checklist

When touching Live, worker stream loop, or browser ingest:

```
- [ ] ai_config.bbox_overlay: always true — clean JPEG + stream_meta (not double boxes)
- [ ] Metadata includes pipeline_id + model_type; client filters wrong pipeline
- [ ] target_fps / ai_fps defaults (12 / 6) or explicit in dialog + vision_service.start
- [ ] Stream loop publishes video before awaiting AI (background _run_ai_pass task)
- [ ] Browser: BrowserIngestCoordinatorService (one WS per feed per tab)
- [ ] Browser worker: stream_fps_limiter before pop; _decode_browser_latest drains stale
- [ ] ws-blob-canvas: coalesce blobs while decode in flight; no awaitingVideoSync reset on every meta
- [ ] Sibling running pipelines on same camera_id → LIVE_VIEW.SIBLING_* banner
- [ ] i18n en.json + th.json for any new Live/pipeline copy
```

## RBAC / Enterprise admin checklist

When touching permissions, custom roles, Settings → Enterprise, or Users role assignment:

```
- [ ] ENABLE_RBAC_AUTH exposed as rbac_auth in system_features + compose api (default 1)
- [ ] New tenant permission → DEFAULT_PERMISSIONS + KNOWN_PERMISSIONS in rbac_service
- [ ] Endpoint uses require_permission (not require_role) unless superadmin-only
- [ ] Login/SSO JWT embeds assigned_role_code + permissions[] (rbac_service.jwt_permission_claims)
- [ ] Frontend: TokenService.getPermissions() + RbacService.hasPermission() JWT fallback
- [ ] Custom role CRUD: system roles not editable; permissions from catalog only
- [ ] User assignment: PUT /enterprise/rbac/users/{id}/assignment + invalidate current_user_cache
- [ ] User list/detail: enrich_user_responses → assigned_role_code / assigned_role_name
- [ ] Saved views: page_key in events|pipelines|cameras; per-page read/write permission map in enterprise.py
- [ ] Tests: test_enterprise_rbac_auth.py + test_users.py; docs enterprise-schema-migration.md
```

## Settings shell checklist

When adding or changing tenant **Settings** UI:

```
- [ ] Route: settings.routes.ts child + settingsPermissionGuard / settingsIntegrationGuard as needed
- [ ] Nav: settings-nav.component.ts items() mirrors guard visibility (SettingsPageService signals)
- [ ] State: forms/save in SettingsPageService; section component injects page service only
- [ ] Layout: SettingsLayoutComponent left rail + router-outlet; UnsavedChangesGuard on layout
- [ ] i18n: SETTINGS.* keys (en.json + th.json); breadcrumb settingsSubSeg in app-breadcrumb.component.ts
- [ ] Chrome: app-settings-nav (`ivap-section-rail`); layout `ivap-section-shell`; section body `ivap-panel` + settings-section-header
- [ ] Docs: docs/frontend-ui-chrome.md § Settings navigation
```

## Navigation hubs checklist (Live / Cameras / AI Studio)

When adding or changing a **section hub** (left rail + child routes):

```
- [ ] app.routes.ts → loadChildren → {feature}.routes.ts; static path segments before :param (e.g. live overview|wall|playback before :pipelineId)
- [ ] Layout: ivap-section-page + ivap-section-shell; nav component uses ivap-section-rail (no feature-specific rail SCSS)
- [ ] Tenant sidebar: single top-level link per hub (no nested section links in primary nav)
- [ ] Legacy redirects if URL moved (e.g. /app/video-wall → /app/live/wall)
- [ ] Breadcrumb: AppBreadcrumbComponent {feature}SubSeg map
- [ ] Pipeline stream /app/live/{uuid}: route data liveStreamLayout; TenantLayout highlights Pipelines not Live monitor
- [ ] Docs: docs/frontend-ui-chrome.md
```

## Settings enterprise panels checklist

When touching Settings → Data Exports / Delivery Logs / Enterprise RBAC:

```
- [ ] Routes: /app/settings/data-exports | delivery-logs | enterprise (settings:write guard)
- [ ] Nav labels: SETTINGS.DATA_EXPORTS_TAB / SETTINGS.DELIVERY_LOGS_TAB / ENTERPRISE.SETTINGS_TAB (en.json + th.json)
- [ ] Data exports: DATA_EXPORTS.* i18n; GET/POST /enterprise/export-jobs; resolveApiMediaUrl for download
- [ ] Delivery logs: NOTIFICATION_LOGS.* i18n; GET /enterprise/notification-deliveries (settings:read)
- [ ] Channel/status labels match backend (line/webhook/email/telegram/discord; success/failed/skipped)
- [ ] Enterprise RBAC panel: custom roles + permission catalog (settings:write)
```

## Data integration checklist

When touching Settings → Data Integration, integration routing, or delivery retries:

```
- [ ] Feature flag: ENABLE_DATA_INTEGRATION exposed as system_features.data_integration
- [ ] Default behavior: compose/.env.example keeps ENABLE_DATA_INTEGRATION default = 1
- [ ] S3 media (if used): ENABLE_INTEGRATION_S3_MEDIA + INTEGRATION_S3_BUCKET → integration_s3_media flag; gate UI s3_presigned option
- [ ] Route + nav: /app/settings/integration; SETTINGS.INTEGRATION_TAB (en.json + th.json)
- [ ] Panel: SettingsIntegrationComponent → app-integration-routing-panel
- [ ] Tenant + RBAC: integrations:read/write/deliveries:read (fallback settings:* for legacy roles)
- [ ] Integration endpoint API: GET/POST/PATCH/DELETE /enterprise/integrations + GET /enterprise/integrations/{id}
- [ ] Preview/test API: POST /enterprise/integrations/{id}/preview and /test-send (test-send runs prepare_outbound_media)
- [ ] Transports: transport_type http_webhook | kafka_topic (gate kafka on kafka_broker flag)
- [ ] Media modes: media_delivery_mode url | http_multipart | s3_presigned (validate in integration_media + create/update)
- [ ] Event filter supports pipeline_ids (plus event_types/severities)
- [ ] Batch: batch_enabled incompatible with http_multipart; batch flush per-event S3 presign OK
- [ ] Delivery logs API: GET /enterprise/integrations/deliveries with destination/status filters
- [ ] Per-row retry API: POST /enterprise/integrations/deliveries/{delivery_id}/retry
- [ ] Bulk retry API: POST /enterprise/integrations/deliveries/retry-bulk (filtered scope + limit)
- [ ] Retry enqueue: integration_service.enqueue_delivery() (batch buffer vs immediate queue)
- [ ] Bulk retry UX: ConfirmDialogComponent + disabled state + tooltip when no retryable rows
- [ ] Retry summary UX: show retryable/total counter with warning tone when retryable > 0
- [ ] i18n: INTEGRATION.* keys in both en.json and th.json (transport, media, Kafka hints)
- [ ] SSRF: validate_integration_endpoint_url on create/update; validate_endpoint_target for kafka topics
- [ ] UI: visual field mapper (mapped_v1), batch/computed/redact, transport + media selectors
- [ ] Tests: test_integration_service + test_integration_media + test_enterprise_integrations + test_integration_url_guard
- [ ] Docs: docs/data-integration-blueprint.md when changing phases/contracts
```

## Additional resources

- File map and compose services: [reference.md](reference.md)
- Enterprise conventions: [../enterprise-platform/SKILL.md](../enterprise-platform/SKILL.md)
- **SaaS PPE go-live:** `docs/plan-hub/ivap-plan-kanban.html`, `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md`, `docs/checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md`, `docs/แนวทางเทรนโมเดล-SaaS-PPE.md`
- **Product Hub:** `docs/product-hub/ivap-product-overview.html`, `docs/product-hub/README.md`, `scripts/capture-product-hub-screenshots.ps1`
