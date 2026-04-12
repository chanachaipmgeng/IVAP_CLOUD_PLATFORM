# อ้างอิงหน้า Frontend และโครงสร้างโค้ด

เทคโนโลยี: **Angular 21** (standalone, zoneless, Signals), **Angular Material**, **TailwindCSS v4**, **ngx-translate** (TH/EN)

---

## 1. เส้นทาง (Routes) และ Guard

| Path | Guard | คำอธิบาย |
|------|-------|-----------|
| `/login` | — | เข้าสู่ระบบ |
| `/superadmin/companies` | auth + superadmin | จัดการบริษัท |
| `/superadmin/models` | auth + superadmin | โมเดล AI ระดับแพลตฟอร์ม |
| `/superadmin/logs` | auth + superadmin | System Health (รวม proxy `/health/detailed`) |
| `/superadmin/audit-logs` | auth + superadmin | Audit logs — ตาราง + ตัวกรอง + pagination |
| `/superadmin/feature-flags` | auth + superadmin | สลับ feature flags แพลตฟอร์ม |
| `/app/dashboard` | auth + tenant | แดชบอร์ด |
| `/app/locations` | auth + tenant | สถานที่ |
| `/app/cameras` | auth + tenant | กล้อง — พรีวิว inline บนการ์ด (grid) / dialog (table); ทดสอบสตรีมใน Add/Edit dialog |
| `/app/pipelines` | auth + tenant | Pipeline |
| `/app/algorithms` | auth + tenant | ร้านอัลกอริทึม |
| `/app/events` | auth + tenant | ประวัติอีเวนต์ — โหมด All / **Face recognition** (`GET /events/faces`) + กรอง pipeline/status + คอลัมน์สรุปชื่อใบหน้า |
| `/app/users` | auth + tenant | จัดการผู้ใช้ |
| `/app/users/:id/face` | auth + tenant | ลงทะเบียนใบหน้า (หน้าเต็ม) |
| `/app/face-monitor` | auth + tenant | มอนิเตอร์ใบหน้า (สตรีม + log) |
| `/app/settings` | auth + tenant | ตั้งค่าบริษัท — แท็บ Notifications, AI Thresholds และ **API Keys** (แสดงเมื่อ `company_admin` หรือ `superadmin` ที่มี `company_id`) |
| `/app/live/:pipelineId` | auth + tenant | ดูสตรีมสดตาม pipeline |
| `/app/ai-studio/playground` | auth + tenant | ทดสอบรูป |
| `/app/ai-studio/datasets` | auth + tenant | ชุดข้อมูล |
| `/app/ai-studio/training` | auth + tenant | ศูนย์ฝึก |
| `/error/500` | — | หน้า error เซิร์ฟเวอร์ |
| `**` | — | 404 |

Layout: **`SuperadminLayoutComponent`** / **`TenantLayoutComponent`** — แจ้งเตือนเรียลไทม์และ badge มักอยู่ที่ tenant layout

---

## 2. โครงสร้างโฟลเดอร์ `frontend/src/app`

| โฟลเดอร์ | หน้าที่ |
|----------|--------|
| `core/models/` | interface ข้อมูล (user, event, pipeline, ai-studio, …) |
| `core/services/` | เรียก API, WebSocket, token, export — รวม **`api-key.service`**, **`superadmin-platform.service`** (feature flags + audit logs) |
| `core/guards/` | `authGuard`, `superadminGuard`, `tenantGuard` |
| `core/interceptors/` | แนบ JWT |
| `core/base/` | `base.component` (ถ้าใช้ร่วม) |
| `layouts/` | shell หน้า superadmin / tenant |
| `features/` | โมดูลตามหน้าจอ (lazy load) — กล้อง: `camera-list`, `camera-dialog`, `camera-stream-preview`, `camera-preview-dialog` |
| `shared/components/` | UI ใช้ซ้ำ (skeleton, dialog, empty state, error pages, …) |

**สไตล์:** `src/tailwind.css` นำเข้า Tailwind แยกจาก `styles.scss` — ลำดับใน `angular.json` ต้องใส่ Tailwind ก่อน SCSS

**Environment:** `environment.ts` / `environment.prod.ts` — production ใช้ path `/api/v1` ผ่าน Nginx

---

## 3. พฤติกรรมสำคัญของ UI

- สถานะ mutable ใน component ใช้ **`signal()`** — หลัง subscribe ต้อง `.set()` / `.update()`
- WebSocket: **`WebSocketService`** — reconnect แบบ exponential backoff สำหรับ pipeline stream / events; **พรีวิวกล้อง** ใช้ `connectCameraPreview()` **ไม่ retry**
- ข้อผิดพลาดทั่วโลก: **`GlobalErrorHandler`** + Toastr
- เสียงแจ้งเตือน: `assets/sounds/` (เช่น `alert.mp3`)

---

## 4. พร็อกซี (Production)

`frontend/nginx.conf` — proxy `/api/` และ WebSocket ไป backend; รองรับ SPA fallback (`try_files`)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) · [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md)
