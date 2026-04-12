# อ้างอิง API และ WebSocket

คำนำหน้าเส้นทางทั้งหมดของ REST คือ **`/api/v1`** (ยกเว้น health/metrics ที่รากแอป)

แหล่งอ้างอิงหลักฉบับโต้ตอบ: **`http://<host>:8000/docs`** (OpenAPI / Swagger)

---

## 1. Authentication (`/api/v1/auth`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| POST | `/auth/login` | สาธารณะ | Login — มี rate limit **5 ครั้ง/นาที** |
| POST | `/auth/register` | superadmin | สร้างผู้ใช้ |
| GET | `/auth/me` | ล็อกอินแล้ว | ข้อมูลผู้ใช้ปัจจุบัน (ใช้ `UserResponse.from_user()` — รวม `has_face_enrolled`) |

การยืนยันตัวตน REST: header **`Authorization: Bearer <JWT>`**

---

## 2. Superadmin (`/api/v1/superadmin`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/superadmin/companies` | รายการบริษัททั้งหมด |
| POST | `/superadmin/companies` | สร้างบริษัท |
| GET | `/superadmin/companies/{company_id}` | รายละเอียดบริษัท |
| PUT | `/superadmin/companies/{company_id}` | แก้ไขบริษัท |
| POST | `/superadmin/models` | อัปโหลดโมเดล AI ระดับแพลตฟอร์ม |
| GET | `/superadmin/models` | รายการโมเดลทั้งหมด |
| PUT | `/superadmin/models/{model_id}` | แก้ไขโมเดล |

---

## 3. Users (`/api/v1/users`)

| Method | Path | สิทธิ์โดยสรุป | คำอธิบาย |
|--------|------|----------------|-----------|
| GET | `/users` | company_admin / superadmin | รายการผู้ใช้ (tenant) |
| GET | `/users/{user_id}` | ล็อกอินแล้ว | รายละเอียด — ขึ้นกับนโยบายการเข้าถึงในโค้ด |
| PUT | `/users/{user_id}` | admin+ | แก้ไข |
| DELETE | `/users/{user_id}` | admin+ | ลบแบบ soft — ตั้ง `is_active = false` (ตาม `user_service`) |
| POST | `/users/{user_id}/face` | admin+ | อัปโหลดรูปลงทะเบียนใบหน้า (embedding) |
| POST | `/users/{user_id}/face/enroll` | admin+ | **alias** เดียวกับ `/face` |

การตอบกลับรายการ/รายละเอียดผู้ใช้รวม **`has_face_enrolled`** (boolean)

---

## 4. Locations (`/api/v1/locations`)

| Method | Path |
|--------|------|
| GET | `/locations` |
| POST | `/locations` |
| GET | `/locations/{location_id}` |
| PUT | `/locations/{location_id}` |
| DELETE | `/locations/{location_id}` |

---

## 5. Cameras (`/api/v1/cameras`)

| Method | Path | หมายเหตุ |
|--------|------|-----------|
| POST | `/cameras` | สร้างกล้อง (`stream_url`, `protocol`) |
| POST | `/cameras/batch` | นำเข้าเป็นกลุ่ม (เช่น CSV ตาม schema ที่ API กำหนด) |
| GET | `/cameras` |
| GET | `/cameras/{camera_id}` |
| PUT | `/cameras/{camera_id}` |
| DELETE | `/cameras/{camera_id}` |

---

## 6. Pipelines (`/api/v1/pipelines`)

| Method | Path |
|--------|------|
| POST | `/pipelines` |
| GET | `/pipelines` |
| GET | `/pipelines/{pipeline_id}` |
| PUT | `/pipelines/{pipeline_id}` |
| POST | `/pipelines/{pipeline_id}/start` | ตรวจทรัพยากรแล้ว enqueue ไป worker |
| POST | `/pipelines/{pipeline_id}/stop` |

---

## 7. Events (`/api/v1/events`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/events` | รายการอีเวนต์ — query filters ตาม OpenAPI |
| GET | `/events/faces` | อีเวนต์จดจำใบหน้า (`event_type` ที่เกี่ยวกับ face recognition) |
| GET | `/events/pending-count` | จำนวนอีเวนต์ค้าง (badge แดชบอร์ด) |
| GET | `/events/{event_id}` |
| PUT | `/events/{event_id}/handle` | อัปเดตสถานะ handled/dismissed ฯลฯ |

ฟิลด์สำคัญของอีเวนต์: `event_type`, `payload` (JSONB), `snapshot_url`, `clip_url`, `confidence`, `status`, `handled_by`, `handled_at`

---

## 8. Algorithms (`/api/v1/algorithms`)

| Method | Path |
|--------|------|
| GET | `/algorithms` | รายการ — มักมี cache |
| GET | `/algorithms/categories` |
| GET | `/algorithms/{code}` |
| POST | `/algorithms` | มักจำกัด superadmin (ดู OpenAPI) |
| PUT | `/algorithms/{code}` |

---

## 9. Settings (`/api/v1/settings`)

| Method | Path |
|--------|------|
| GET | `/settings` | ตั้งค่าบริษัทรวม |
| PUT | `/settings/notifications` | LINE / Webhook ฯลฯ |
| PUT | `/settings/ai-config` | ค่า default AI / JSONB |

---

## 10. AI Studio (`/api/v1/ai-studio`)

| Method | Path | สิทธิ์โดยสรุป |
|--------|------|----------------|
| POST | `/ai-studio/playground/image` | ล็อกอิน — รัน inference บนรูป |
| POST | `/ai-studio/datasets` | admin+ |
| GET | `/ai-studio/datasets` |
| GET | `/ai-studio/datasets/{dataset_id}` |
| POST | `/ai-studio/datasets/{dataset_id}/images` | admin+ — อัปโหลดหลายไฟล์ |
| DELETE | `/ai-studio/datasets/{dataset_id}` | admin+ |
| POST | `/ai-studio/train` | admin+ — สร้างงานฝึก |
| GET | `/ai-studio/train` |
| GET | `/ai-studio/train/{job_id}` |
| POST | `/ai-studio/train/{job_id}/cancel` | admin+ |

---

## 11. WebSocket (`/api/v1/ws`)

การยืนยันตัวตน: query **`?token=<JWT>`**

| Path | การใช้งาน |
|------|------------|
| `/ws/stream/{pipeline_id}` | สตรีมเฟรมวิดีโอ (ไบนารี) — ตรวจสิทธิ์ pipeline ตามบริษัท; เฉพาะ `role=superadmin` เท่านั้นที่ข้าม company check ได้ |
| `/ws/events` | อีเวนต์ JSON แบบเรียลไทม์ |

---

## 12. รากแอป (ไม่มี `/api/v1`)

| Method | Path |
|--------|------|
| GET | `/health` |
| GET | `/health/detailed` |
| GET | `/metrics` | สำหรับ Prometheus |

---

## 13. API Keys (`/api/v1/api-keys`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| POST | `/api-keys` | company_admin+ | สร้าง API key (raw key จะแสดง**ครั้งเดียว**) |
| GET | `/api-keys` | company_admin+ | รายการ API key ที่ active ของบริษัท |
| DELETE | `/api-keys/{key_id}` | company_admin+ | ยกเลิก/revoke API key |

---

## 14. Feature Flags (`/api/v1/superadmin/feature-flags`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/superadmin/feature-flags` | ดูสถานะ feature flags ทั้งหมด |
| PUT | `/superadmin/feature-flags/{flag_name}` | เปิด/ปิด flag — body: `{"enabled": true/false}` |

Flags: `ENABLE_FACE_RECOGNITION`, `ENABLE_AI_STUDIO`, `ENABLE_VIDEO_ANALYTICS`, `ENABLE_LINE_NOTIFY`, `ENABLE_WEBHOOK`, `ENABLE_TRAINING`

---

## 15. Dashboard Analytics (`/api/v1/dashboard`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/dashboard/summary` | สรุปรวม: total events, pending, active cameras, running pipelines |
| GET | `/dashboard/events-by-day` | จำนวน event ต่อวัน (query: `days=7`) |
| GET | `/dashboard/events-by-type` | แยกตาม event_type (query: `days=30`) |
| GET | `/dashboard/events-by-status` | แยกตาม status (pending/handled/dismissed) |

---

## 16. Audit Logs (`/api/v1/superadmin/audit-logs`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| GET | `/superadmin/audit-logs` | superadmin | ดูบันทึก user actions (filter: company_id, user_id, action, resource_type) |

---

## 17. หมายเหตุสำหรับผู้พัฒนา

- ค่า **`FeatureFlag`** ใน `feature_flags.py` สามารถนำไปผูก endpoint ด้วย `require_flag` — สถานะการใช้งานจริงดูที่แต่ละ router

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md)
