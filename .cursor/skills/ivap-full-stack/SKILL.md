---
name: ivap-full-stack
description: ทักษะสำหรับพัฒนา Full-stack (Angular Frontend, FastAPI Backend, AI Worker) รวมถึง Checklist และ UI Standards
---
# IVAP Full-stack Skill

ทักษะและการตรวจสอบสำหรับ Agent ในการพัฒนาโปรเจกต์ AI Vision (IVAP) 

## 1. Frontend UI Chrome Standards (Angular 21 + Material 3)

เมื่อสร้างหรือแก้ไขหน้าจอ (Components) ต้องปฏิบัติตาม M3 Standards:
- **Layout:** ใช้ `ivap-app-shell` และ `.ivap-panel`
- **Dialogs:** ใช้ Host class `ivap-m3-native` สำหรับ Dialog เสมอ และปุ่ม Cancel ใช้ `mat-stroked-button`
- **Animation:** ห้ามใช้ Cyber-border ใน App Shell, ให้ใช้ Hybrid motion ผ่าน `html.ivap-brand-motion` และ `brand-motion.scss`
- **Media/Video/Event Cards:** ส่วนที่มีการแสดงผลวิดีโอ (Video Wall, Live Stream, หน้ากล้อง) และการ์ดข้อมูล (Events, Pipelines) ให้ใส่แถบหน้าต่างจำลองด้านบนด้วย `<div class="m3-chrome-bar">` พร้อม `span.m3-chrome-dot` 3 จุด และเพิ่ม Hover Effect ให้การ์ดยกตัวเมื่อนำเมาส์ชี้ (`transition-transform duration-300 hover:-translate-y-1 hover:shadow-lg` หรือ `shadow-2xl`) เพื่อให้ความรู้สึกเป็น Modern Dashboard
- **Components (canonical — อย่า hand-roll):** หัวหน้าจอ list/hub `app-page-header` (detail page: `app-detail-header`); ว่าง `app-empty-state`; loading list/card `app-skeleton-loader`; KPI `app-kpi-grid`/`app-statistics-card`; toolbar ตาราง `app-data-table-toolbar`; แบ่งหน้า `app-ivap-paginator`; สลับมุมมอง `app-view-toggle`; ยืนยันลบ `ConfirmDialogComponent`. (`mat-progress-spinner` เล็กในปุ่ม/dialog ใช้ได้). ดู `.cursor/rules/angular-frontend.mdc`
- **Forms:** ฟิลด์ filter/toolbar ใช้ `IvapFormFieldDirective` (`ivapField="form"|"toolbar"`) บน **`mat-form-field` โดยตรง** — หลีกเลี่ยง `<app-ivap-form-field>` wrapper ใน toolbar
- **Form focus (กรอบซ้อน):** global `:focus-visible { box-shadow: var(--ring-focus) }` ใน `tokens.scss` **ห้าม** ไปซ้อน input ใน `mat-form-field` — Material ใช้ `mdc-notched-outline` อยู่แล้ว; exclusion อยู่ใน `tokens.scss` (ดู `docs/frontend-ui-chrome.md` § Form fields → Focus ring). **อย่า** override `background-color` ให้ทุก `.mdc-text-field` ใน `styles.scss` (outlined ต้องโปร่งใส)

### Layout spacing (H11–H14)

- Shell `#main-content` มี `p-6` + `.ivap-page-shell` แล้ว — **ห้าม** `p-4`/`p-6`/`p-8` ซ้ำที่ root หน้า
- Panel: `.ivap-panel` + **`.ivap-panel-body`** (แทน `p-4 sm:p-6 md:p-8`)
- Vertical rhythm: **`.ivap-page-stack`** บน root list/hub (แทน `space-y-6` ad-hoc)
- Form แคบ: **`.ivap-page-narrow`** (Profile, enrollment)
- Gate: `node frontend/scripts/layout-audit.mjs` · ดู `docs/frontend-ui-chrome.md` § Layout utilities

## 2. Navigation Hubs Checklist

หน้าจอหลักที่มี Left Section Rail (เช่น Live, Cameras, AI Studio, Superadmin ops):
- [ ] ใช้ `ivap-section-rail` ในการแสดงเมนูด้านซ้าย
- [ ] สำหรับหน้า Settings ให้ใช้ `SettingsPageService` เพื่อจัดการ Child routes (`/app/settings/*`)
- [ ] สำหรับหน้า Pipeline ให้ใช้ Sidebar ควบคู่กับ Pipeline stream
- [ ] **Command Center** = ฮับ Map \| Wall (`/app/command-center/map` · `/wall`); Video Wall ไม่ใช่หน้า Live แยก (legacy `/app/live/wall` redirect); **Playback** คง `/app/live/playback` + deep link จาก incident (`camera_id`, `start_date`)

## 3. Data Integration Checklist

สำหรับการเชื่อมต่อระบบภายนอก:
- [ ] Outbound webhooks & Kafka (ต้องมี Delivery logs)
- [ ] รองรับ Multipart / S3 Media upload
- [ ] อ่านรายละเอียดเพิ่มเติมได้ที่ `docs/data-integration-blueprint.md`

## 4. AI Pipelines Checklist (ROI & Bulk Actions)

เมื่อทำ UX เกี่ยวกับ Cameras และ Pipelines:
- [ ] **ROI (Region of Interest)** ตั้งที่หน้า Pipelines / dialog ขั้น 3 เท่านั้น — ไม่มีปุ่ม ROI หน้ากล้อง
- [ ] หน้ารายการ `/app/pipelines`: **`app-kpi-grid`** + **`app-statistics-card`** — KPI Running/Stopped/Error คลิกกรอง (`ivap-kpi-filter-btn`); อย่า hand-roll stat chips แบบเก่า
- [ ] Toolbar แยก **`ivap-filter-toolbar`** (search, location, ROI, schedule, saved views) กับ **`ivap-page-toolbar`** (columns, export, preset, view toggle)
- [ ] Start/Stop lifecycle: API ตั้ง **`starting`/`stopping`** (ไม่ optimistic `running`/`stopped`) — worker confirm หลังเฟรมแรก / ใน `finally`; FE poll **`GET /pipelines/{id}/health`** ด้วย **`BYPASS_CACHE`** ทุก 3s สูงสุด 120s; ready = `db_status==='running' && worker_heartbeat`; toast `WORKER_READY` / timeout
- [ ] Health monitor: auto-resume เมื่อ `running`/`starting` ไม่มี heartbeat (หลัง grace); **`stopping` ค้าง** >60s ไม่มี heartbeat → force `stopped` (`stop_force`) — อย่าปล่อย deadlock
- [ ] แถว error: แสดง **`last_error_message`** + ปุ่ม **Restart**; Live click เฉพาะ **`isRowLiveReady()`**
- [ ] Preset: **`PresetCameraSelectDialogComponent`** → `POST /from-preset` → **`openDialog(..., { focusRoi: true })`** — ห้าม `prompt()`
- [ ] Bulk: start/stop/**duplicate**/delete — ปุ่ม **`ivap-bulk-action--success|muted|danger`**; select-all-by-filter สูงสุด 500 id
- [ ] Grid / Command Center: live WS thumb สูงสุด **4** running; CC เติมการ์ด preview นิ่งถึง 8 — ห้ามเปิด player ซ้ำ pipeline เดียวกัน (hover/incident ใช้ snapshot); ส่ง **`[pipeline]`** ให้ `app-wall-slot-player` (WHEP/timeout/browser ingest)
- [ ] Row menu: **`#sharedPipeMenu`** + **`rowMenuContext`** signal (หนึ่ง mat-menu — แก้ ref collision ใน `@for`)
- [ ] List API filters: `location_id`, `has_roi`, `has_schedule` (+ saved views)
- [ ] Mobile ≤639px: default grid ถ้าไม่มี `localStorage` `pipeline_view_mode`
- [ ] ต้องรองรับ Bulk / Duplicate / Export CSV+Excel
- [ ] อ่านรายละเอียดเพิ่มเติมที่ `docs/ไปป์ไลน์-UX-และ-ROI.md` และ `docs/screens/pipelines.md`
- [ ] **กล้องเบราว์เซอร์ (getUserMedia)** ใช้ได้เฉพาะ secure context (`https://` หรือ localhost) — บนมือถือผ่าน LAN ต้องเปิด HTTPS ก่อน (`docker-compose.https.yml` + `scripts/setup-https-cert.ps1`); ดู [[angular-frontend]]

## 5. Runtime Feature Flags & Per-tenant Overrides

สำหรับ flag ที่ปรับพฤติกรรม runtime (ไม่ใช่ build-time):
- [ ] Frontend อ่านผ่าน `SystemFeaturesService` (`GET /system/features`) — seed ด้วย safe defaults, ใช้ signal `features()` / `ensureLoaded()`
- [ ] `GET /system/features` เป็น **optional-auth**: anonymous = platform defaults (env); authenticated = merge `Company.feature_overrides` (whitelist `OVERRIDABLE_FEATURE_KEYS` ใน `system_features.py`, **bool-only**) ทับ env defaults
- [ ] login/SSO ต้อง `systemFeatures.refresh()` และ logout ต้อง `systemFeatures.reset()` (ทำใน `AuthService`) ไม่งั้น override ของ tenant จะไม่มีผล/ค้างข้ามผู้ใช้
- [ ] ตั้ง/แก้ override ที่ superadmin company dialog แบบ tri-state (Inherit/On/Off) → `PUT /superadmin/companies/{id}`
- [ ] เพิ่ม feature ที่ override ได้: ต้องแก้ **ทั้ง** whitelist ฝั่ง backend และรายการใน dialog ให้ตรงกัน

## 5.5 Data freshness & E2E (2026-07)

- **Cache interceptor**: ทุก GET ถูกแคช 60s โดย `core/interceptors/cache.interceptor.ts` และ mutation สำเร็จจะ auto-evict `/api/v1/<resource>` family — ถ้า mutation กระทบ resource อื่นให้เรียก `evictHttpCache('/api/v1/<resource>')` เอง; ห้ามแก้อาการข้อมูลเก่าด้วย reload hack
- **Health endpoints ห้ามแคช**: `PipelineService.getHealth` / `getHealthBatch` ต้องตั้ง **`BYPASS_CACHE`** (poll 3s vs cache 60s → timeout ปลอม)
- **หลังสร้าง/แก้ข้อมูลแล้ว list ต้องอัปเดตทันที** — backend การันตี read-your-writes แล้ว (`DbSessionMiddleware` commit ก่อนส่ง response) ถ้าเจอ stale ให้สงสัยแคชฝั่ง FE ก่อน
- **E2E**: `PLAYWRIGHT_BASE_URL=http://127.0.0.1:4250 npx playwright test business-flow` (รันกับ dev server); spec ใหม่ให้ใช้ pattern จาก `e2e/business-flow.spec.ts` — selector แบบ language-agnostic (`formControlName`/icon/data-testid), suppress welcome wizard (`ivap_welcome_seen`), `fillStable()` กัน dialog ล้างค่า, ลบข้อมูลที่สร้างผ่าน API ใน `afterAll` ด้วย unique run id

## 5.6 Live / Pipeline / Events stability (2026-08)

- **Stream first-frame timeout**: `ws-blob-canvas` retry backoff (อย่า `EMPTY` ถาวร); ส่ง `[pipeline]` เพื่อ WHEP / browser-ingest / timeout policy
- **Browser camera**: ไม่มีเฟรม → worker publish `waiting_for_feed` — UI แสดงป้ายรอ (ไม่ใช่จอดำเงียบ); ingest ต้องเปิดหน้า Live ของกล้องนั้น
- **Start browser pipeline จากรายการ**: อย่า poll health จน timeout — dialog ชวนเปิด Live (`PIPELINES.BROWSER_START_*`) แทน (ดู `pipeline-list.component.ts`)
- **Events ingest**: worker `XADD ai_vision:events_stream` (+ PUBLISH สำหรับ `/ws/events`); API `event_consumer` = `XREADGROUP` + **XAUTOCLAIM** + reader/flusher แยก; cooldown ต่อ label ผ่าน Redis
- **Live JPEG fanout**: `stream_fanout.py` — 1 Redis pubsub ต่อ channel ต่อ process (retry เมื่อ Redis blip)
- **Metrics**: `ai_vision_events_stream_length` / `_pending` + alerts `EventsStreamBacklogHigh` / `EventsStreamPendingHigh`; auto-resume counter label `force_stopped`

## 5.7 Inference performance (model cache + Triton)

เมื่อแตะ worker inference / compose GPU:

- [ ] **Shared cache**: YOLO + InsightFace ผ่าน `model_cache.acquire_*` (ref-count); face lock **ต่อ instance** ไม่ใช่ process-wide
- [ ] **Device เดียว**: playground / enroll / pipeline / warmup ใช้ `WORKER_DEVICE` เดียวกัน
- [ ] **NVDEC**: GPU compose `ENABLE_HW_DECODE=1` (default); `docker-compose.worker-cpu.yml` บังคับ `0`
- [ ] **motion_skip**: preset `th_ppe_core` เปิด `motion_skip_inference` แล้ว — pipeline เก่าที่สร้างก่อนอัปเดตต้องแก้ `ai_config` เอง
- [ ] **Triton** (`INFERENCE_BACKEND=triton` ใน `.env` + `docker compose --profile triton up -d triton`):
  - InsightFace: detect local → embed ผ่าน Triton (`predict_face_embeddings_sync`); YOLO: allowlist `TRITON_YOLO_WEIGHTS` (หรือ `TRITON_YOLO_WEIGHT` ตัวเดียว) + ไม่เปิด tracking — `yolo_eligible` / `triton_yolo_model_name` (PPE → repo `ivap_th_ppe_core_v1`, dims `[7,-1]`)
  - Export ใน worker แล้ว `docker cp` กลับ `./triton/model_repository` (worker ไม่ mount `/models`) — ดู `triton/model_repository/README.md`; PPE: `--yolo-model-name ivap_th_ppe_core_v1 --skip-insightface`
  - Blackwell (RTX 50xx): image ≥ `25.02-py3` — อย่าใช้ `24.10`
  - Verify: log `Triton sync client connected` + counter `ai_vision_triton_face_embed_frames_total{backend="triton"}`
- [ ] **Clip finalize async**: detection publish ทันทีหลัง snapshot; clip เขียน background ผ่าน `worker_media.persist_clip_frames` จาก `clip_buffer` (รอ `clip_post_seconds`) — **ห้าม** steal frame จาก `rtsp_cap`/browser ใน AI task
- [ ] **Worker media**: snapshots/clips ผ่าน `get_media_storage()` (`worker/worker_media.py`); DB เก็บ stable path; API `resolve_media_url` ตอนตอบ
- [ ] **VRAM admission**: `VRAM_ADMISSION_MIN_MB` (>0) ปฏิเสธ start เมื่อทุก CUDA worker free VRAM ต่ำกว่าเกณฑ์ (heartbeat `cuda_free_mb`)
- [ ] **Live player cap**: `MAX_CONCURRENT_LIVE_PLAYERS` (=4) ใน `@app/core/constants/live-player-limits` — pipelines grid + Command Center + Video Wall ใช้ค่าเดียวกัน; ช่องเกินใช้ still preview
- Rule ละเอียด: [[ai-worker]] · CLAUDE.md Optional Services

## 5.8 Media storage & enterprise guards

- [ ] Media ใหม่: `get_media_storage().save` + stable path ใน DB + `resolve_media_url` ตอนตอบ (S3) — [[enterprise-platform]] · `docs/media-storage-s3.md`
- [ ] `S3MediaStorage` cache boto3 client ต่อ instance — อย่าสร้าง client ใหม่ทุก `save`/`delete`
- [ ] Event bulk notify: preload `CompanySetting` ต่อ company แล้วส่ง `company_settings=` ให้ `notify_event` — อย่า query ซ้ำทุก event
- [ ] Tenant service queries: มี `company_id` หรือ `# noqa: company-id` — `python scripts/check_tenant_company_id.py`
- [ ] Preset: เคารพ `catalog_ready` จาก `GET /pipelines/presets` (Plus disabled จนกว่า catalog+weights)
- [ ] Feature flags FE อ่าน `SystemFeaturesService` — อย่า hardcode; SMS ไม่ใช่ช่องทางที่ “ส่งสำเร็จ” จนกว่า gateway จริง

## การอัปเดตแผนงาน
เมื่อพัฒนาฟีเจอร์ใดๆ สำเร็จตามแผน Go-live อย่าลืมเข้าไปอัปเดตไฟล์ `docs/plan-hub/kanban-data.json` ด้วยการเปลี่ยนสถานะเป็น "done" และขยับค่า `_version` (Timestamp) เพื่อให้ Agent และผู้ใช้มีข้อมูลตรงกัน

## 6. SaaS PPE Go-Live Checklist (ลูกค้าแรก — ประเทศไทย)

อ้างอิง: `docs/checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md` · `docs/แนวทางเทรนโมเดล-SaaS-PPE.md` · rule [[saas-ppe-go-live]]

### 6.1 โมเดลและ bootstrap

- [ ] น้ำหนักใน `./models/` (mount → `/app/models_store`): `yolov8n.pt` + `ivap_th_ppe_core_v1.pt`
- [ ] รัน `.\scripts\bootstrap-ppe-models.ps1` หรือ `docker compose exec api python -m scripts.bootstrap_ppe_models`
- [ ] Promote หลังเทรน: `--install-ppe-core path/to/best.pt` แล้ว `python -m scripts.sync_platform_models`
- [ ] ตรวจ `GET /api/v1/superadmin/platform-models/health` → `all_healthy: true`
- [ ] **โมเดล v1 ปัจจุบัน (job `092bb62c`):** class `helmet`, `head`, `vest` — preset แจ้งเตือน `event_labels: ["head"]` (ยังไม่ครอบ `no_vest` จนกว่าจะเทรนรอบใหม่ตาม `datasets/th-ppe-core-v1/data.yaml`)

### 6.2 Pipeline preset `th_ppe_core`

- [ ] Preset JSON: `backend/app/data/pipeline_presets/th_ppe_core.json`
- [ ] API: `GET /api/v1/pipelines/presets` (มี `catalog_ready`), `POST /api/v1/pipelines/from-preset` (400 ถ้ายังไม่ ready)
- [ ] **`POST /from-preset` ต้องสร้าง `ai_config.models[]`** (worker cascade loop) — ไม่ใช่แค่ `cascade.models[]`:
  - `person_detection` → `yolov8n.pt`
  - `safety_helmet` + `condition: run_only_if_person_detected` → `ivap_th_ppe_core_v1.pt`
- [ ] Resolve tenant model: ชื่อ catalog, **basename ไฟล์** (`yolov8n.pt`, `ivap_th_ppe_core_v1.pt`), หรือ `algorithm_code` — ดู `resolve_tenant_model_for_catalog_key()` ใน `pipeline_preset_service.py`
- [ ] Worker รองรับ pipeline เก่าที่มีแค่ `cascade.models[]`: `_expand_cascade_models_config()` ใน `pipeline_runner.py`

### 6.3 Smoke & sign-off

```powershell
# หลัง deploy / restart api+worker
docker compose exec api python -m scripts.smoke_go_live --url http://localhost:8000 --ppe-flow
```

`--ppe-flow` ครอบคลุม: login tenant → สร้าง preset → start (`status=starting`) → ตรวจ `models[]` → **stop (`stopping` → poll จน `stopped`) → restart (`starting`)** → poll events 30s

**Manual ที่ยังต้องทำ:** เปิด `/app/live/:id` (กล้อง browser ต้องเปิด Live ถึงส่ง frame) · events จริง · LINE/Webhook · แก้ `stream_url`

### 6.4 Docs Hub ใน Docker

- [ ] `frontend/nginx.conf` — `location ^~ /docs/` อนุญาต iframe (`X-Frame-Options: SAMEORIGIN`) สำหรับ `/superadmin/docs/*`
- [ ] Rebuild frontend image หลังแก้ nginx

## 7. Product Hub & Screen Specs (เอกสารหน้าจอ)

เมื่อเพิ่ม route หรือปรับ UI หน้าหลักอย่างมีนัยสำคัญ:

| ชั้น | Path | เก็บอะไร |
|------|------|----------|
| **สรุป + snapshot** | `docs/product-hub/ivap-product-overview.html` → `SCREENS[]` | `id`, `title`, `route`, `desc`, `purpose`, `usage[]` — **อย่า copy เนื้อหายาวซ้ำ** |
| **รายละเอียดเต็ม** | `docs/screens/{id}.md` | component map, flows, API, responsive, audit |
| **ดัชนี** | `docs/screens/README.md` | ตารางหน้าจอ + วิธีเพิ่ม spec ใหม่ |
| **Audit รวม** | `docs/audit-หน้าจอทั้งระบบ.md` | สรุป B/C sections ต่อกลุ่มหน้าจอ |

**Checklist หลังแก้หน้าจอ:**
- [ ] อัปเดต `SCREENS` ใน Product Hub (สรุป 2–3 บรรทัด)
- [ ] อัปเดต `docs/screens/{id}.md` ถ้าโครงสร้าง UI / API / interactions เปลี่ยน
- [ ] รัน `.\scripts\capture-product-hub-screenshots.ps1` เมื่อ layout เปลี่ยนชัดเจน (ค่าเริ่มต้น: content only + dark; ใช้ `-Light` ถ้าต้องการธีมสว่าง)
- [ ] Toolbar หน้า list/dashboard: `ivap-filter-toolbar` + `ivapField="toolbar"`; ปุ่ม action → `ivap-page-toolbar` (ดู `docs/frontend-ui-chrome.md`)

### แคป Snapshot (Playwright)

| ตัวเลือก | คำสั่ง / env | ผลลัพธ์ |
|----------|--------------|---------|
| **ค่าเริ่มต้น** | `.\scripts\capture-product-hub-screenshots.ps1` | `#main-content` สำหรับ `/app/*`, `/superadmin/*` · viewport 1440×900 · ธีม **dark** |
| ธีมสว่าง | `-Light` หรือ `IVAP_THEME=light` | ตั้ง `localStorage.ai_vision_theme` + `ivap-theme-light` |
| App shell เต็ม | `-FullChrome` หรือ `IVAP_CONTENT_ONLY=0` | รวม sidebar + header |
| ข้าม superadmin | `IVAP_SKIP_SUPER=1` | — |

Public/auth/error: แคป viewport หรือ full-page (`landing`) — ไม่ใช้ `#main-content`

Rule: `.cursor/rules/product-hub.mdc` · คู่มือ: `docs/product-hub/README.md`

## 8. Tenant form fields (UI ↔ DB)

เมื่อเพิ่ม/แก้ฟอร์ม tenant ให้เทียบ **schema ฝั่ง API** (`backend/app/schemas/`) กับ payload จริงใน dialog/service — **create path ต้องส่งฟิลด์เดียวกับ update** ถ้า form มีให้กรอก

| หน้าจอ | สถานะ (มิ.ย. 2569) | หมายเหตุ |
|--------|-------------------|----------|
| `/app/company` | ครบ tenant-editable | `TenantCompanyProfileService`; `slug`/quotas read-only |
| `/app/cameras/list` dialog | create + update สอดคล้อง | `POST /cameras` ส่ง `is_active`, `external_id`, `tags`, `force_hls` |
| `/app/settings/notifications` | save ลบ channel ได้ | `saveNotifications()` ส่ง `telegram: null` / `discord_webhook_url: null` / `email.recipients: []` — backend `setting_service` **pop** key เมื่อ value เป็น `null` |
| `/app/locations` dialog | edit: `is_active` toggle | create ใช้ default DB `true` |
| `/app/profile` | แก้ `full_name` | **`PUT /users/me`** (ทุก role ที่ login) — ไม่ใช้ `PUT /users/{id}` (ต้อง `users:write`) |
| `/app/pipelines` dialog | ชื่อ + performance tuning | optional `name`; collapsible `motion_skip_*`, `stream_jpeg_quality`, `nms_threshold` ใน advanced step |

**Notifications save — อย่า:**
- spread `...prevCh` แล้ว omit key เมื่อ user เคลียร์ฟิลด์ (channel เก่าค้างใน DB)
- ใช้ `recipients.length ? recipients : prevEmail['recipients']` (เคลียร์อีเมลใน UI ไม่ลบใน DB)

**Profile — อย่า:** เรียก `UserService.update(id, …)` จาก `/app/profile` สำหรับ role `user` (403) — ใช้ `UserService.updateMe()`.

**Verify:** `npm run i18n:check` · smoke ตาม checklist D.5 (test send + เคลียร์ channel) · `docs/checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md` § E.1
