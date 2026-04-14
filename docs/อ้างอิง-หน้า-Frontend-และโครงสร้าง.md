# อ้างอิงหน้า Frontend และโครงสร้างโค้ด

เทคโนโลยี: **Angular 21** (standalone, zoneless, Signals), **Angular Material**, **TailwindCSS v4**, **ngx-translate** (TH/EN)

---

## 1. เส้นทาง (Routes) และ Guard

| Path | Guard | คำอธิบาย |
|------|-------|-----------|
| `/login` | — | เข้าสู่ระบบ |
| `/superadmin/companies` | auth + superadmin | จัดการบริษัท — เมนูแถว **Manage members / face data** เรียก **`Router.navigate`** ไป **`/app/users?company_id=`** (หลีกเลี่ยงปัญหา `routerLink` ใน `mat-menu`) |
| `/superadmin/users` | auth + superadmin | **ผู้ใช้ทั้งระบบ** — ตาราง + กรองบริษัท / role / ค้นหา + paginator; เรียก **`GET /superadmin/users`** ผ่าน **`SuperadminPlatformService.listPlatformUsers`**; เปิดจัดการต่อใน tenant ได้ที่ **`/app/users?company_id=`** |
| `/superadmin/models` | auth + superadmin | โมเดล AI ระดับแพลตฟอร์ม |
| `/superadmin/logs` | auth + superadmin | System Health (รวม proxy `/health/detailed`) |
| `/superadmin/audit-logs` | auth + superadmin | Audit logs — ตาราง + ตัวกรอง + pagination |
| `/superadmin/feature-flags` | auth + superadmin | สลับ feature flags แพลตฟอร์ม |
| `/superadmin/observability` | auth + superadmin | สรุปคิว/Redis (เรียก `GET /superadmin/observability`) |
| `/app/dashboard` | auth + tenant | แดชบอร์ด — Alarm picture wall ใช้ **`resolveApiMediaUrl(snapshot_url)`**; การ์ดสรุป **face events 24h** (`listFaces` + `start_date`); คลิกการ์ด → **`EventDetailDialogComponent`** (snapshot + clip + payload) |
| `/app/locations` | auth + tenant | สถานที่ |
| `/app/locations/:locationId/map` | auth + tenant | **E-Map** — อัปโหลดแผนชั้น + วางตำแหน่งกล้องบนแผนที่ (`emap-location`) |
| `/app/cameras` | auth + tenant | กล้อง — พรีวิว inline บนการ์ด (grid) / dialog (table); ทดสอบสตรีมใน Add/Edit dialog; โปรโตคอล **file** + อัปโหลด VOD; โปรโตคอล **browser** + คัดลอกลิงก์ ingest |
| `/app/cameras/ingest/:feedId` | auth + tenant | **ส่งภาพจากกล้องเบราว์เซอร์** — `getUserMedia` + JPEG ทาง WebSocket ไป `/ws/browser-ingest/{feedId}` (`BrowserCameraIngestComponent`) |
| `/app/video-wall` | auth + tenant | **วิดีโอวอลล์** — กริดสตรีมหลาย pipeline + sidebar อีเวนต์เรียลไทม์; คลิกแถวไป **`/app/live/{pipelineId}`**; ปุ่ม **info** เปิด **`EventDetailDialogComponent`** (สร้าง `EventResponse` จาก payload WS + **`event-detail-from-live.ts`**); toast + เสียงในเพจ (tenant layout **ไม่**ยิง toast/เสียงซ้ำเมื่ออยู่ path นี้ — ยังนับ badge) |
| `/app/pipelines` | auth + tenant | Pipeline |
| `/app/algorithms` | auth + tenant | ร้านอัลกอริทึม |
| `/app/events` | auth + tenant | ประวัติอีเวนต์ — โหมด All / **Face recognition** (`GET /events/faces`) + กรอง pipeline/status (ป้าย pipeline แสดง **กล้อง → โมเดล** จาก `PipelineResponse`) + คอลัมน์สรุปชื่อใบหน้า; รายละเอียดผ่าน **`EventDetailDialogComponent`** / **`EventDetailViewComponent`** (snapshot + **clip** + payload) |
| `/app/users` | auth + tenant | จัดการผู้ใช้ — **superadmin** เข้าได้เมื่อ URL มี **`?company_id=`** (ดู `tenantGuard`); รองรับลงทะเบียนใบหน้า / **ล้าง embedding** (`DELETE /users/{id}/face`) |
| `/app/users/:id/face` | auth + tenant | ลงทะเบียนใบหน้า (หน้าเต็ม ngx-webcam) — superadmin ควรมี **`?company_id=`** เหมือนกัน |
| `/app/face-monitor` | auth + tenant | มอนิเตอร์ใบหน้า (สตรีม + log) |
| `/app/settings` | auth + tenant | ตั้งค่าบริษัท — แท็บ Notifications, AI Thresholds และ **API Keys** (แสดงเมื่อ `company_admin` หรือ `superadmin` ที่มี `company_id`) |
| `/app/live/:pipelineId` | auth + tenant | ดูสตรีมสดตาม pipeline |
| `/app/ai-studio/playground` | auth + tenant | ทดสอบรูปและ/หรือคลิปวิดีโอ (Playground) |
| `/app/ai-studio/datasets` | auth + tenant | ชุดข้อมูล |
| `/app/ai-studio/training` | auth + tenant | ศูนย์ฝึก |
| `/error/500` | — | หน้า error เซิร์ฟเวอร์ |
| `**` | — | 404 |

Layout: **`SuperadminLayoutComponent`** / **`TenantLayoutComponent`** — แจ้งเตือนเรียลไทม์และ badge มักอยู่ที่ tenant layout; เมนู sidebar ของ tenant ใช้ **`NAV.*`** ผ่าน `ngx-translate` (`tenant-layout`)

---

## 2. โครงสร้างโฟลเดอร์ `frontend/src/app`

| โฟลเดอร์ | หน้าที่ |
|----------|--------|
| `core/models/` | interface ข้อมูล (user, event, pipeline, ai-studio, …) |
| `core/services/` | เรียก API, WebSocket, token, export — รวม **`api-key.service`**, **`superadmin-platform.service`** (feature flags + audit logs) |
| `core/guards/` | `authGuard`, `superadminGuard`, **`tenantGuard`** — superadmin เข้า `/app/**` ได้เฉพาะเมื่อมี query **`company_id`** เป็น UUID ที่ถูกต้อง (มิฉะนั้น redirect ไป `/superadmin/companies`) |
| `core/interceptors/` | แนบ JWT |
| **`core/utils/api-media-url.ts`** | **`resolveApiMediaUrl()`** / **`getApiOrigin()`** — แปลง `snapshot_url` / `clip_url` จาก API ให้ชี้ origin ที่ถูก; บน **localhost + API คนละพอร์ตกับ ng serve** ใช้ **`location.origin`** เพื่อให้สื่อผ่าน **`proxy.conf.json`** (`/snapshots`, `/clips`) แบบ same-origin |
| `core/base/` | `base.component` (ถ้าใช้ร่วม) |
| `layouts/` | shell หน้า superadmin / tenant |
| `features/` | โมดูลตามหน้าจอ (lazy load) — กล้อง: `camera-list`, `camera-dialog`, `camera-stream-preview`, `camera-preview-dialog`, **`browser-camera-ingest`** |
| `shared/components/` | UI ใช้ซ้ำ (skeleton, dialog, empty state, error pages, …) |

**สไตล์:** `src/tailwind.css` นำเข้า Tailwind แยกจาก `styles.scss` — ลำดับใน `angular.json` ต้องใส่ Tailwind ก่อน SCSS

**Environment:** `environment.ts` (dev: `apiUrl` + `staticUrl` เป็น `http://localhost:8000...`) / `environment.prod.ts` (path `/api/v1`, `staticUrl` ว่าง — โหลด API และสื่อผ่าน Nginx บน origin เดียวกัน) — ฟิลด์ **`apiMediaOrigin`** (ว่างได้) ใช้บังคับ origin ของ snapshot/clip เมื่อจำเป็น

**Dev server:** `angular.json` → `serve.options.proxyConfig` = **`frontend/proxy.conf.json`** — โปร็กซี่ **`/snapshots`** และ **`/clips`** ไป `http://localhost:8000`

---

## 3. พฤติกรรมสำคัญของ UI

- สถานะ mutable ใน component ใช้ **`signal()`** — หลัง subscribe ต้อง `.set()` / `.update()`
- WebSocket: **`WebSocketService`** — reconnect แบบ exponential backoff สำหรับ pipeline stream / events; **พรีวิวกล้อง** ใช้ `connectCameraPreview()` **ไม่ retry**
- **Pipeline dialog**: ROI แบบสี่เหลี่ยมหรือ **polygon** บน canvas + cascade `ai_config.models[]` รองรับ **smart crop** ต่อขั้น (ตรงกับ `validate_pipeline_ai_config`)
- ข้อผิดพลาดทั่วโลก: **`GlobalErrorHandler`** + Toastr
- เสียงแจ้งเตือน: `assets/sounds/` (เช่น `alert.mp3`)

---

## 4. พร็อกซี (Production)

`frontend/nginx.conf` — proxy **`/api/`**, WebSocket **`/api/v1/ws/`**, **`/snapshots/`**, **`/clips/`** ไป backend; รองรับ SPA fallback (`try_files`)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) · [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md)
