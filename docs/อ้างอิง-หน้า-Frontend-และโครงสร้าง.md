# อ้างอิงหน้า Frontend และโครงสร้างโค้ด

เทคโนโลยี: **Angular 21** (standalone, zoneless, Signals), **Angular Material**, **TailwindCSS v4**, **ngx-translate** (TH/EN)

**UI ร่วม (list/table):** แถบเปลี่ยนหน้า **`app-ivap-paginator`**; ช่องค้นหา/ตัวกรอง — **`mat-form-field ivapField="toolbar"`** + **`IvapFormFieldDirective`** + `[ivapFieldWidth]` จาก `ivap-form-field.constants.ts` ใน `.ivap-filter-toolbar` (ห้ามใช้ `<app-ivap-form-field>` ห่อ control) — ดู **`docs/frontend-ui-chrome.md`** § Pagination / Form fields

---

## 1. เส้นทาง (Routes) และ Guard

| Path | Guard | คำอธิบาย |
|------|-------|-----------|
| `/login` | — | เข้าสู่ระบบ |
| `/superadmin/companies` | auth + superadmin | จัดการบริษัท — เมนูแถว **Manage members / face data** เรียก **`Router.navigate`** ไป **`/app/users?company_id=`**; **เปิดโมเดล AI ของบริษัท** → **`/app/ai-models?company_id=`** (หลีกเลี่ยงปัญหา `routerLink` ใน `mat-menu` เมื่อจำเป็น) |
| `/superadmin/users` | auth + superadmin | **ผู้ใช้ทั้งระบบ** — ตาราง + กรองบริษัท / role / ค้นหา + **`app-ivap-paginator`**; เรียก **`GET /superadmin/users`** ผ่าน **`SuperadminPlatformService.listPlatformUsers`**; เปิดจัดการต่อใน tenant ได้ที่ **`/app/users?company_id=`** |
| `/superadmin/models` | auth + superadmin | **Global models** — `GlobalModelsComponent` + `AIModelDialogComponent`; สร้าง/แก้ไข; เลือก *ทุกบริษัท* หรือ company เดียว (สอดคล้อง `POST /superadmin/models`) |
| `/superadmin/logs` | auth + superadmin | System Health (รวม proxy `/health/detailed`) |
| `/superadmin/audit-logs` | auth + superadmin | Audit logs — ตาราง + ตัวกรอง + **`app-ivap-paginator`** |
| `/superadmin/feature-flags` | auth + superadmin | สลับ feature flags แพลตฟอร์ม |
| `/superadmin/observability` | auth + superadmin | สรุปคิว/Redis (เรียก `GET /superadmin/observability`) |
| `/app/dashboard` | auth + tenant | **แดชบอร์ด** — KPI 5 การ์ด; toolbar `ivap-filter-toolbar` (ช่วง 7/14/30 วัน + `RANGE_PERIOD`, กรองกล้อง/pipeline) + `ivap-page-toolbar` (แจ้งเตือน, รีเฟรช); กริดหลัก: stacked bar + ป้าย label / ประเภท (donut) + **เหตุการณ์ล่าสุด** (12 รายการ scroll); **insights** (hourly, top cameras, DOW×hour heatmap, top pipelines); WS live + `pendingNewCount` banner; aggregates รวม **`detections_by_label`**; คลิกการ์ด → **`EventDetailDialogComponent`**; ECharts **`ChartThemeService`** |
| `/app/analytics` | auth + tenant | **Advanced Analytics** — ตัวกรองวันที่ (7/30/90/กำหนดเอง) + Pipeline/Camera; โหลดสรุป **`DashboardService.getAggregates()`** → **`GET /dashboard/aggregates`** พร้อม **`heatmap_timezone`** (IANA จากเบราว์เซอร์) และแสดง heatmap ตาม **`events_heatmap_timezone`**; กราฟ ECharts แบบ **tree-shake** (`core/echarts/register-echarts.ts` รวม Heatmap/VisualMap + **`provideEchartsCore`** lazy import); ธีมจาก **`ChartThemeService`** — **Export Excel** และ **Export PDF** (snapshot กราฟรวม heatmap เมื่อ export) |
| `/app/playback` | auth + tenant | **redirect** → `/app/live/playback` |
| `/app/command-center` | auth + tenant | **Command Center hub** — default → `/map`; section rail Map \| Wall |
| `/app/command-center/map` | auth + tenant | **แผนที่ + เหตุการณ์สด** — Leaflet geo / floor plan, camera cards, event panel |
| `/app/command-center/wall` | auth + tenant | **วิดีโอวอลล์** — `VideoWallComponent`; toast/เสียงในเพจ |
| `/app/live` | auth + tenant | **Live routes** — `loadChildren` → `live.routes.ts`; playback คงอยู่; overview/wall = redirect |
| `/app/live/overview` | auth + tenant | **redirect** → `/app/command-center/map` (ยุบรวม Command Center) |
| `/app/live/wall` | auth + tenant | **redirect** → `/app/command-center/wall` |
| `/app/live/playback` | auth + tenant | **Playback** — `GET /cameras/{id}/recordings`; **`PLAYBACK.*`** i18n; deep link จาก incident |
| `/app/video-wall` | auth + tenant | **redirect** → `/app/command-center/wall` |
| `/app/locations` | auth + tenant | สถานที่ |
| `/app/locations/:locationId/map` | auth + tenant | **E-Map** — อัปโหลดแผนชั้น + วางตำแหน่งกล้องบนแผนที่ (`emap-location`) |
| `/app/cameras` | auth + tenant | **redirect** → `/app/cameras/list` |
| `/app/cameras/list` | auth + tenant | กล้อง — hub layout + section rail; ตาราง/grid, **`preview_image_url`**, ping, chip → `/app/pipelines?camera_id=` |
| `/app/cameras/health` | auth + tenant | NOC camera health heatmap |
| `/app/cameras/ingest/:feedId` | auth + tenant | **ส่งภาพจากกล้องเบราว์เซอร์** — ไม่มี hub chrome (`BrowserCameraIngestComponent`) |
| `/app/pipelines` | auth + tenant | **Pipeline** — KPI grid (clickable status); table/grid (`pipeline_view_mode`, mobile default grid ≤639px); filters: search, **`location_id`**, **`has_roi`**, **`has_schedule`**, saved views; start poll health 3s×120s; **`last_error_message`** + Restart; bulk start/stop/**duplicate**/delete (500); preset dialog → ROI; export CSV/Excel; **`#sharedPipeMenu`**; grid live thumb (4 WS + Snapshot badge); legacy **`openRoi=1`**, **`newPipelineCamera`**, **`prefill_algorithm`** — ดู [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) |
| `/app/algorithms` | auth + tenant | ร้านอัลกอริทึม |
| `/app/events` | auth + tenant | **บันทึกเหตุการณ์** — สรุปสถิติ (`summary` จาก API), มุมมอง **การ์ด/ตาราง**, กรอง pipeline/status/ค้นหา, โหมด All / Face; แถบ live + bulk handle/dismiss/delete; รูป list ใช้ **`snapshot_thumbnail_url`**; แสดง **`camera_name`**, **`pipeline_label`**, **`handled_by_name`**; query จาก Playback (`camera_id`, ช่วงเวลา); **`EventDetailDialogComponent`** |
| `/app/ai-models` | auth + tenant + permission | **โมเดล AI ต่อบริษัท** — ต้อง **`models:read`** (route guard); อัปโหลด/แก้ไขต้อง **`models:write`** |
| `/app/users` | auth + tenant | จัดการผู้ใช้ — คอลัมน์ role แสดง **`assigned_role_name`** (custom role = chip cyan); dialog เลือก tenant role แล้ว **`PUT /enterprise/rbac/users/{id}/assignment`** |
| `/app/users/:id/face` | auth + tenant | ลงทะเบียนใบหน้า (หน้าเต็ม ngx-webcam) — superadmin ควรมี **`?company_id=`** เหมือนกัน |
| `/app/face-monitor` | auth + tenant | มอนิเตอร์ใบหน้า — **`app-media-player`** (`ws_canvas`) โครง overlay เดียวกับหน้า Live (มุม cyan, REC, เวลาเฟรมล่าสุด/นับเฟรม, เต็มจอ/แคป); log `face_recognition`; กล้อง browser ใช้ canvas ซ่อน + `drawTarget` สำหรับ ingest |
| `/app/settings` | auth + tenant | **redirect** → `/app/settings/notifications`; hub + section rail (ไม่มี `mat-tab-group`) |
| `/app/settings/notifications` … `/integration` | auth + tenant | หน้าย่อยตั้งค่า — ดู `settings.routes.ts` + `SettingsPageService` |
| `/app/live/:pipelineId` | auth + tenant | สตรีมไปป์ไลน์เดียว — ซ่อน hub header/rail; sidebar ไฮไลต์ **ไปป์ไลน์**; **`app-media-player`** + WS; browser: ingest strip + canvas ซ่อน |
| `/app/ai-studio` | auth + tenant | **redirect** → `playground`; hub + `aiStudioFeatureGuard` |
| `/app/ai-studio/playground` | auth + tenant | **Playground** — รูป วิดีโอ เว็บแคม หรือกล้องของ tenant |
| `/app/ai-studio/datasets` | auth + tenant | **ชุดข้อมูล** |
| `/app/ai-studio/datasets/:id` | auth + tenant | รายละเอียดชุดข้อมูล สร้างสแนปช็อต และคืนค่าจากเวอร์ชันหลังยืนยัน |
| `/app/ai-studio/datasets/:id/annotate/:imageIndex` | auth + tenant | annotation editor |
| `/app/ai-studio/training` | auth + tenant | **ศูนย์ฝึก** |
| `/app/ai-studio/training/:id` | auth + tenant | รายละเอียดงานเทรน |
| `/app/ai-studio/compare` | auth + tenant | เทียบผลประเมินล่าสุดของโมเดลสองตัว; เทียบเวอร์ชันของโมเดลเดียวอยู่ที่หน้าโมเดลบริษัท |
| `/app/ai-studio/drift-alerts` | auth + tenant | drift alerts |
| `/error/500` | — | หน้า error เซิร์ฟเวอร์ |
| `**` | — | 404 |

Layout: **`SuperadminLayoutComponent`** / **`TenantLayoutComponent`** — preload **`RbacService.refresh()`**; sidebar กรอง **`hasPermission()`**; กลุ่ม **ไปป์ไลน์ & ดูสด** (Pipelines → Live → Events); **`isNavItemActive()`** + **`live-route-url.ts`**; route animation ผ่าน **`injectRouteAnimationState()`**; อีเวนต์ **`WebSocketService.connectEvents()`**

---

## 2. โครงสร้างโฟลเดอร์ `frontend/src/app`

| โฟลเดอร์ | หน้าที่ |
|----------|--------|
| `core/models/` | interface ข้อมูล (user, event, pipeline, ai-studio, …) |
| `core/services/` | เรียก API, WebSocket, token, export — รวม **`RbacService`** (`GET /enterprise/rbac/me`), **`EnterpriseService`** (RBAC CRUD, export, SSO), **`SystemFeaturesService`** (`rbac_auth`), **`dashboard.service`**, **`chart-theme.service`**, **`api-key.service`**, **`superadmin-platform.service`** |
| `core/guards/` | `authGuard`, `superadminGuard`, **`tenantGuard`**, **`permissionGuard(...)`** (route ที่ต้อง permission เช่น `models:read`), **`companyAdminGuard`** (fallback legacy + RBAC `settings:write`) |
| `core/interceptors/` | แนบ JWT |
| **`core/utils/api-media-url.ts`** | **`resolveApiMediaUrl()`** / **`getApiOrigin()`** — แปลง `snapshot_url` / `clip_url` / path ใต้ **`/clips/...`** (รวมหน้า **Playback**) / **`/playground/...`**; **`proxy.conf.json`** โปร็กซี่ **`/playground`** ไป API เหมือน `/snapshots`, `/clips` |
| `core/base/` | `base.component` (ถ้าใช้ร่วม) |
| `layouts/` | shell หน้า superadmin / tenant |
| `features/` | โมดูลตามหน้าจอ (lazy load) — กล้อง: `camera-list`, `camera-dialog`, `camera-stream-preview`, `camera-preview-dialog`, **`browser-camera-ingest`** |
| `shared/components/` | UI ใช้ซ้ำ (skeleton, dialog, empty state, error pages, …) |

**สไตล์:** `src/tailwind.css` นำเข้า Tailwind แยกจาก `styles.scss` — ลำดับใน `angular.json` ต้องใส่ Tailwind ก่อน SCSS

**Environment:** `environment.ts` (dev: **`apiUrl: '/api/v1'`**, `staticUrl` ว่าง, **`wsUrl`** ชี้ `ws(s)://<host ปัจจุบัน>/api/v1/ws`) / `environment.prod.ts` (path `/api/v1`, getter `wsUrl` ตาม origin) — **`apiMediaOrigin`** (ว่างได้) บังคับ origin สื่อเมื่อจำเป็น

**Dev server:** `proxy.conf.json` — โปร็กซี **`/api`** (รวม WebSocket), **`/snapshots`**, **`/clips`**, **`/playground`** ไป `http://localhost:8000`

---

## 3. พฤติกรรมสำคัญของ UI

- สถานะ mutable ใน component ใช้ **`signal()`** — หลัง subscribe ต้อง `.set()` / `.update()`
- WebSocket: **`WebSocketService`** — reconnect แบบ exponential backoff สำหรับ pipeline stream; **`connectEvents()`** ใช้สาย events เดียว (กรอง `pipeline_id` ที่ client); **พรีวิวกล้อง** ใช้ `connectCameraPreview()` **ไม่ retry**
- **สื่อ:** ใช้ **`app-media-player`** เป็นจุดรวม (`ws_canvas` / `html5` / `chrome_only`); พรีวิวกล้องรวมใน **`CameraStreamPreviewComponent`** (ห่อ media player); อย่าเปิด `blob:` บน `<img [src]>` สำหรับสตรีมความถี่สูง — ใช้ path ผ่าน **`drawBlobToCanvas`**
- **Pipeline dialog**: ROI สี่เหลี่ยม / **polygon** + cascade `ai_config.models[]` + **smart crop** + ขั้น **Alerts** (`face_alert_mode`, **`event_label_mode` / `event_labels`**, เกณฑ์, cooldown, **ตารางเวลา schedule**) — รองรับ **`MAT_DIALOG_DATA`** แบบห่อ `{ pipeline, focusRoi?, defaultCameraId? }` เพื่อโฟกัสส่วน ROI หรือสร้าง pipeline พร้อมเลือกกล้อง — **ROI ตั้งที่นี่เท่านั้น** (หน้ากล้องลิงก์มาที่รายการ pipeline ที่กรองแล้ว ไม่เปิด dialog อัตโนมัติเมื่อมีแค่ `?camera_id=`)
- ข้อผิดพลาดทั่วโลก: **`GlobalErrorHandler`** + Toastr
- เสียงแจ้งเตือน: `assets/sounds/` (เช่น `alert.mp3`)

---

## 4. พร็อกซี (Production)

`frontend/nginx.conf` — proxy **`/api/`**, WebSocket **`/api/v1/ws/`**, **`/snapshots/`**, **`/clips/`** ไป backend; รองรับ SPA fallback (`try_files`)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) · [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) · [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md)
