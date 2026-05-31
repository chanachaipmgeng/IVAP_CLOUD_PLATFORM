# อ้างอิงหน้า Frontend และโครงสร้างโค้ด

เทคโนโลยี: **Angular 21** (standalone, zoneless, Signals), **Angular Material**, **TailwindCSS v4**, **ngx-translate** (TH/EN)

---

## 1. เส้นทาง (Routes) และ Guard

| Path | Guard | คำอธิบาย |
|------|-------|-----------|
| `/login` | — | เข้าสู่ระบบ |
| `/superadmin/companies` | auth + superadmin | จัดการบริษัท — เมนูแถว **Manage members / face data** เรียก **`Router.navigate`** ไป **`/app/users?company_id=`**; **เปิดโมเดล AI ของบริษัท** → **`/app/ai-models?company_id=`** (หลีกเลี่ยงปัญหา `routerLink` ใน `mat-menu` เมื่อจำเป็น) |
| `/superadmin/users` | auth + superadmin | **ผู้ใช้ทั้งระบบ** — ตาราง + กรองบริษัท / role / ค้นหา + paginator; เรียก **`GET /superadmin/users`** ผ่าน **`SuperadminPlatformService.listPlatformUsers`**; เปิดจัดการต่อใน tenant ได้ที่ **`/app/users?company_id=`** |
| `/superadmin/models` | auth + superadmin | **Global models** — `GlobalModelsComponent` + `AIModelDialogComponent`; สร้าง/แก้ไข; เลือก *ทุกบริษัท* หรือ company เดียว (สอดคล้อง `POST /superadmin/models`) |
| `/superadmin/logs` | auth + superadmin | System Health (รวม proxy `/health/detailed`) |
| `/superadmin/audit-logs` | auth + superadmin | Audit logs — ตาราง + ตัวกรอง + pagination |
| `/superadmin/feature-flags` | auth + superadmin | สลับ feature flags แพลตฟอร์ม |
| `/superadmin/observability` | auth + superadmin | สรุปคิว/Redis (เรียก `GET /superadmin/observability`) |
| `/app/dashboard` | auth + tenant | แดชบอร์ด — Alarm picture wall ใช้ **`resolveApiMediaUrl(snapshot_url)`**; การ์ดสรุป **face events 24h** (`listFaces` + `start_date`); คลิกการ์ด → **`EventDetailDialogComponent`** (snapshot + clip + payload); กราฟ ECharts ใช้ **`ChartThemeService`** (สี/แกน/tooltip ร่วมกับ Analytics) |
| `/app/analytics` | auth + tenant | **Advanced Analytics** — ตัวกรองวันที่ (7/30/90/กำหนดเอง) + Pipeline/Camera; โหลดสรุป **`DashboardService.getAggregates()`** → **`GET /dashboard/aggregates`** พร้อม **`heatmap_timezone`** (IANA จากเบราว์เซอร์) และแสดง heatmap ตาม **`events_heatmap_timezone`**; กราฟ ECharts แบบ **tree-shake** (`core/echarts/register-echarts.ts` รวม Heatmap/VisualMap + **`provideEchartsCore`** lazy import); ธีมจาก **`ChartThemeService`** — **Export Excel** และ **Export PDF** (snapshot กราฟรวม heatmap เมื่อ export) |
| `/app/playback` | auth + tenant | **Playback** — โหลดรายการจาก **`GET /cameras/{id}/recordings`** (`RecordingListResponse`: `items` + `total`); ส่ง **`start_date` / `end_date` (ISO)** + **`source`** (`all` / **`db`** / `filesystem`) + **`skip`/`limit`** + **`mat-paginator`**; คลิปเล่นผ่าน **`app-media-player`** + URL จาก **`resolveApiMediaUrl(path)`**; ป้าย **`source`** (event / filesystem), ลิงก์ **ดาวน์โหลด / แท็บใหม่** และ **`/app/events`** พร้อม query (`camera_id`, `start_date`, `end_date`); ข้อความ i18n คีย์ **`PLAYBACK.*`** |
| `/app/locations` | auth + tenant | สถานที่ |
| `/app/locations/:locationId/map` | auth + tenant | **E-Map** — อัปโหลดแผนชั้น + วางตำแหน่งกล้องบนแผนที่ (`emap-location`) |
| `/app/cameras` | auth + tenant | กล้อง — **default ตาราง**; grid แสดง **`preview_image_url`** snapshot (คลิก thumbnail → dialog พรีวิว); badge **เปิด/ปิดใช้งาน** (`is_active`) แยกจาก **ping ออนไลน์/ออฟไลน์** (RTSP DESCRIBE, auto หลังโหลด); ตัวกรอง **connectivity** (client-side); chip/ปุ่ม **ไปป์ไลน์** → `/app/pipelines?camera_id=`; grid: Play+Edit หลัก, Ping/Pipelines/Delete ในเมนู; dialog แก้ไข: **`is_active`**, snapshot, toast **`pipelines_stopped`**; **file** / **browser** |
| `/app/cameras/ingest/:feedId` | auth + tenant | **ส่งภาพจากกล้องเบราว์เซอร์** — `getUserMedia` + JPEG ทาง WebSocket ไป `/ws/browser-ingest/{feedId}` (`BrowserCameraIngestComponent`) |
| `/app/video-wall` | auth + tenant | **วิดีโอวอลล์** — กริดสตรีมหลาย pipeline + **สปินเนอร์โหลดต่อช่อง** จนได้เฟรมแรก; sidebar อีเวนต์เรียลไทม์; คลิกแถวไป **`/app/live/{pipelineId}`**; ปุ่ม **info** เปิด **`EventDetailDialogComponent`**; toast + เสียงในเพจ (layout ไม่ซ้ำบน path นี้) |
| `/app/pipelines` | auth + tenant | **Pipeline** — table/grid (`pipeline_view_mode`); **`summary`** stat chips; กรอง **`camera_id`** + แบนเนอร์ ping; bulk start/stop/delete + เลือกทั้งหมดตามตัวกรอง (500); duplicate → dialog; export CSV; ROI บนแถว; grid live thumb (4 running/หน้า); legacy **`openRoi=1`**, **`newPipelineCamera`**, **`prefill_algorithm`** — ดู [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) |
| `/app/algorithms` | auth + tenant | ร้านอัลกอริทึม |
| `/app/events` | auth + tenant | **บันทึกเหตุการณ์** — สรุปสถิติ (`summary` จาก API), มุมมอง **การ์ด/ตาราง**, กรอง pipeline/status/ค้นหา, โหมด All / Face; แถบ live + bulk handle/dismiss/delete; รูป list ใช้ **`snapshot_thumbnail_url`**; แสดง **`camera_name`**, **`pipeline_label`**, **`handled_by_name`**; query จาก Playback (`camera_id`, ช่วงเวลา); **`EventDetailDialogComponent`** |
| `/app/ai-models` | auth + tenant + **`companyAdminGuard`** | **โมเดล AI ต่อบริษัท** — สรุปสถิติ, การ์ด/ตาราง, ค้นหา/กรอง, mAP + จำนวน pipeline, ปุ่ม **ทดสอบโมเดล** → Playground (`?model_path=&algorithm=&model_id=`); API **`GET /ai-models`** (enriched list), **`PUT`**, **`upload-weight`**, **`versions`**, **`stats`**, **`evaluations`** |
| `/app/users` | auth + tenant | จัดการผู้ใช้ — **superadmin** เข้าได้เมื่อ URL มี **`?company_id=`** (ดู `tenantGuard`); รองรับลงทะเบียนใบหน้า / **ล้าง embedding** (`DELETE /users/{id}/face`) |
| `/app/users/:id/face` | auth + tenant | ลงทะเบียนใบหน้า (หน้าเต็ม ngx-webcam) — superadmin ควรมี **`?company_id=`** เหมือนกัน |
| `/app/face-monitor` | auth + tenant | มอนิเตอร์ใบหน้า — **`app-media-player`** (`ws_canvas`) โครง overlay เดียวกับหน้า Live (มุม cyan, REC, เวลาเฟรมล่าสุด/นับเฟรม, เต็มจอ/แคป); log `face_recognition`; กล้อง browser ใช้ canvas ซ่อน + `drawTarget` สำหรับ ingest |
| `/app/settings` | auth + tenant | ตั้งค่าบริษัท — แท็บ Notifications (LINE, Webhook, **อีเมล** + SMTP ระดับแพลตฟอร์ม), AI Thresholds, **API Keys** (แสดงเมื่อ `company_admin` หรือ `superadmin` ที่มี `company_id`) |
| `/app/live/:pipelineId` | auth + tenant | สตรีมสด — **`app-media-player`** + WS; ตั้ง **`pipelineId` จาก `route.snapshot`** เพื่อต่อสตรีมเร็วขึ้น; กล้อง **browser**: canvas ซ่อน + **`drawTarget`** ให้ inline ingest (ไม่ซ้อนสองวิดีโอ) |
| `/app/ai-studio/playground` | auth + tenant | **Playground** — สถานะ worker/คิว, ประวัติรัน 7 วัน, แท็บรูป/วิดีโอ/เว็บแคม, เมตริก mAP จาก promote/eval, จับคู่ใบหน้า, ขนาดภาพ/เฟรมวิดีโอ, โมเดลที่ใช้จริง + queue wait |
| `/app/ai-studio/datasets` | auth + tenant | **ชุดข้อมูล** — สรุปสถิติ, การ์ด/ตาราง, ค้นหา/กรองสถานะ+หมวด, แสดงจำนวนรูป/งานเทรน/สแนปช็อต, ปุ่มเทรนจากการ์ด |
| `/app/ai-studio/datasets/:id` | auth + tenant | **รายละเอียดชุดข้อมูล** — health/split/class charts, สแนปช็อต, งานเทรนล่าสุด, auto-label, แกลเลอรี+annotate |
| `/app/ai-studio/datasets/:id/annotate/:imageIndex` | auth + tenant | แก้ไข annotation รูปในชุด |
| `/app/ai-studio/training` | auth + tenant | **ศูนย์ฝึก** — สรุปงาน, การ์ด/ตาราง, ชื่อชุดข้อมูลจาก API, ปุ่ม **Resume** เมื่อ `resume_available`, ความคืบหน้า + metrics |
| `/error/500` | — | หน้า error เซิร์ฟเวอร์ |
| `**` | — | 404 |

Layout: **`SuperadminLayoutComponent`** / **`TenantLayoutComponent`** — อีเวนต์เรียลไทม์ผ่าน **`WebSocketService.connectEvents()`** (สาย **`/ws/events` เดียว** แชร์ด้วย `shareReplay`; กรอง pipeline ที่ client); toast + เสียง + badge (กรอง **`PIPELINE_*`** และ dedupe สั้น ๆ); **`AuthService.logout()`** เรียก **`resetSharedEventsConnection()`**; บน **`/app/video-wall`** ไม่ซ้ำ toast จาก layout; เมนู sidebar ใช้ **`NAV.*`** (`tenant-layout`)

---

## 2. โครงสร้างโฟลเดอร์ `frontend/src/app`

| โฟลเดอร์ | หน้าที่ |
|----------|--------|
| `core/models/` | interface ข้อมูล (user, event, pipeline, ai-studio, …) |
| `core/services/` | เรียก API, WebSocket, token, export — รวม **`dashboard.service`** (`getAggregates`), **`chart-theme.service`**, **`api-key.service`**, **`superadmin-platform.service`**; ECharts ลงทะเบียนโมดูลที่ **`core/echarts/register-echarts.ts`** |
| `core/guards/` | `authGuard`, `superadminGuard`, **`tenantGuard`** — superadmin เข้า `/app/**` ได้เฉพาะเมื่อมี query **`company_id`** เป็น UUID ที่ถูกต้อง (มิฉะนั้น redirect ไป `/superadmin/companies`); **`companyAdminGuard`** — หน้า **`/app/ai-models`** สำหรับ **`company_admin`** (+ superadmin ที่ผ่าน tenant) |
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
