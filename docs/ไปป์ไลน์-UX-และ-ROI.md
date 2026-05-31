# ไปป์ไลน์ — หน้ารายการ UX, Bulk, ROI และ Snapshot

เอกสารนี้อธิบายหน้า **`/app/pipelines`** ใน IVAP ตั้งแต่การเชื่อมกับหน้ากล้อง การกรอง/สรุปสถานะ การทำงานเป็นกลุ่ม (bulk) การทำสำเนา การส่งออก CSV และการตั้ง **ROI (โซนตรวจจับ)** ใน dialog — อัปเดตตามการปรับ UX รอบ 1–6

---

## 1. ความสัมพันธ์กับหน้ากล้อง

| หน้า | บทบาท |
|------|--------|
| **`/app/cameras`** | จัดการกล้อง, URL สตรีม, snapshot บนการ์ด, ping, เปิด/ปิดใช้งาน (`is_active`) |
| **`/app/pipelines`** | ผูกกล้องกับโมเดล AI, Start/Stop, ตั้ง ROI, schedule, cascade |

**กฎสำคัญ:** ปุ่ม **ROI / โซนตรวจจับ** อยู่ที่ **หน้า Pipelines เท่านั้น** — หน้ากล้องไม่มีปุ่ม `crop_free` อีกต่อไป

### โฟลว์ที่แนะนำ

```
กล้อง (เพิ่ม/แก้ URL, จับ snapshot)
    ↓ chip ไปป์ไลน์ หรือปุ่ม account_tree
/app/pipelines?camera_id=<uuid>
    ↓ สร้างหรือแก้ pipeline
Pipeline dialog (3 ขั้น) → ตั้ง ROI บน snapshot / เฟรมสด
    ↓ Start
/app/live/:pipelineId หรือ Video wall
```

**Deep-link ที่รองรับ**

| Query | ความหมาย |
|-------|-----------|
| `?camera_id=` | กรองรายการเฉพาะกล้องนั้น + แสดงแบนเนอร์ (ชื่อ, protocol, ping) |
| `?camera_id=&openRoi=1` | (legacy) เปิด dialog แก้ pipeline แรกของกล้อง พร้อมโฟกัสขั้น ROI |
| `?newPipelineCamera=` | สร้าง pipeline ใหม่พร้อมเลือกกล้องล่วงหน้า |
| `?prefill_algorithm=` | สร้าง pipeline พร้อม prefill algorithm ใน cascade |

**หมายเหตุ:** มีแค่ `?camera_id=` **ไม่** เปิด dialog ROI อัตโนมัติ — ผู้ใช้กดปุ่ม ROI บนแถวหรือใช้ `openRoi=1`

---

## 2. หน้ารายการ (`/app/pipelines`)

### 2.1 สรุปสถานะ (Stat chips)

- ตัวเลข **Running / Stopped / Error** มาจาก **`summary`** ใน API (`GET /pipelines`) — **ไม่ใช่**การนับเฉพาะแถวในหน้าปัจจุบัน
- **คลิกชิป** → กรองตามสถานะ; **คลิกซ้ำ** → กลับเป็น All
- มี badge **Live / Connecting** แสดงสถานะ WebSocket อัปเดตสถานะ pipeline

### 2.2 มุมมองตาราง / การ์ด

| รายการ | รายละเอียด |
|--------|-------------|
| **มุมมองเริ่มต้น** | ตาราง (`localStorage` **`pipeline_view_mode`**) |
| **ตาราง** | คอลัมน์ปรับได้ผ่าน **`app-data-table-toolbar`**; checkbox เลือกหลายแถว |
| **การ์ด (grid)** | แสดง snapshot จาก **`cameras.preview_image_url`**; pipeline **running** สูงสุด **4 รายการต่อหน้า** แสดง mini live (WebSocket JPEG) |
| **Skeleton** | แยกแบบ line (ตาราง) vs card (grid) |

### 2.3 ตัวกรองและ Empty state

- **ค้นหา** — ชื่อกล้อง / ชื่อโมเดล (debounce 300 ms)
- **สถานะ** — All / Running / Stopped / Error (toggle หรือ stat chip)
- **กรองกล้อง** — จาก `?camera_id=` หรือเมนู ⋮ → Filter by camera
- **Empty state** แยก 3 กรณี: ไม่มี pipeline เลย / ไม่มี pipeline ของกล้องนี้ / ไม่ตรง filter

### 2.4 แถว / การ์ด — การกระทำหลัก

| การกระทำ | พฤติกรรม |
|----------|----------|
| **Start / Stop** | ปุ่มหลักบนแถวหรือการ์ด |
| **คลิกแถว running** | ไป **`/app/live/:id`** |
| **ROI** (`crop_free`) | เปิด **`PipelineDialogComponent`** ขั้น 3 (`focusRoi: true`) |
| **Stream URL** | ตัดข้อความ + ปุ่มคัดลอก |
| **Chip** | ROI, Schedule, FPS จาก `ai_config` |
| **Worker health** | badge เมื่อ running — จาก **`GET /pipelines/health/batch`** + WS |
| **เมนู ⋮** | Live, ROI, กรองกล้อง, ทำสำเนา, คัดลอก URL, ลบ |

### 2.5 Bulk (หลายรายการ)

1. เลือก checkbox บนแถว / การ์ด
2. เลือกทั้งหน้า → ถ้ามีหลายหน้า จะมีลิงก์ **「เลือกทั้งหมด N pipeline ตามตัวกรอง」** (สูงสุด **500** id)
3. แถบ bulk: **Start / Stop / Delete** + ล้างการเลือก
4. API: **`POST /api/v1/pipelines/bulk-{start|stop|delete}`** — body `{ "pipeline_ids": ["uuid", ...] }` สูงสุด **100 id ต่อคำขอ**; UI แบ่ง chunk อัตโนมัติ
5. ลบหลายรายการ → **`ConfirmDialogComponent`** (แจ้งถ้ามี pipeline ที่ยัง running)

### 2.6 ทำสำเนา (Duplicate)

- เมนู ⋮ → **ทำสำเนา**
- API: **`POST /api/v1/pipelines/{id}/duplicate`** → แถวใหม่ **stopped** คัดลอก `camera_id`, `model_id`, `ai_config`
- หลังสำเร็จ → เปิด **dialog แก้ไข** ทันที (ปรับ config แล้ว Save)

### 2.7 ส่งออก CSV

- ปุ่ม **ส่งออก CSV** ใน toolbar (ข้างสลับ table/grid)
- ดาวน์โหลดแถวตาม **ตัวกรองปัจจุบัน** สูงสุด **500** แถว
- คอลัมน์: id, camera, model, status, protocol, stream_url, location, roi, schedule, fps, created_at
- ไฟล์ UTF-8 BOM — เปิดใน Excel ได้

---

## 3. Dialog สร้าง/แก้ Pipeline (3 ขั้น)

### ขั้น 1 — Stream & model

- เลือกกล้อง + โมเดลหลัก, Target FPS / AI FPS, confidence
- แถบข้อมูลกล้อง: protocol, มี snapshot หรือไม่, สถานะเปิดใช้งาน
- ปุ่มเปิด **dialog กล้อง** เพื่อจับ/อัปโหลด snapshot ใหม่

### ขั้น 2 — Detection cascade

- โซ่ algorithm หลังโมเดลหลัก (`ai_config.models[]`)
- Smart crop, event label filter (include/exclude class)

### ขั้น 3 — ROI, alerts & schedule

**ROI ต้องมีภาพพื้นหลัง (backdrop) ก่อนวาดโซน** — ลำดับ fallback:

```
1. preview_image_url จากกล้อง (โหลดอัตโนมัติเมื่อเข้าขั้น ROI)
2. จับเฟรมจาก Worker preview (RTSP/HTTP — ปุ่มจับจากกล้องจริง)
3. กล้อง browser → getUserMedia ในเบราว์เซอร์
4. ถ้าไม่มีภาพ → grid บน canvas + คำเตือน
```

| โหมด ROI | การใช้งาน |
|----------|-----------|
| **Rectangle** | ลากวาดบน canvas; ลากภายในเพื่อย้าย; ลากมุมเพื่อปรับขนาด; ค่า x/y/w/h  normalized 0–1 |
| **Polygon** | คลิกเพิ่มจุด; **ลากจุดที่มีอยู่** เพื่อย้าย; สูงสุด 32 จุด |

**ปุ่มช่วย:** เปิดหน้ากล้องเพื่อ snapshot, จับเฟรมสด, undo จุด polygon, ล้าง ROI

---

## 4. API ที่เกี่ยวข้อง

### รายการและสรุป

```
GET /api/v1/pipelines
  ?skip=&limit=
  &q=
  &status=running|stopped|error
  &camera_id=<uuid>
  &sort_by=camera_name|status|model_name|created_at|stream_url
  &sort_dir=asc|desc

Response:
{
  "items": [ PipelineResponse, ... ],
  "total": 42,
  "summary": { "running": 5, "stopped": 35, "error": 2, "total": 42 }
}
```

`summary` นับตาม filter **ยกเว้น** `status` (ใช้แสดง stat chips ขณะกรองสถานะ)

### Bulk และ duplicate

```
POST /api/v1/pipelines/bulk-start   { "pipeline_ids": ["...", ...] }  // max 100
POST /api/v1/pipelines/bulk-stop
POST /api/v1/pipelines/bulk-delete

Response: { "ok": 8, "failed": 2, "errors": ["uuid: Pipeline is already running", ...] }

POST /api/v1/pipelines/{id}/duplicate   → 201 PipelineResponse (stopped)
```

### สุขภาพ Worker

```
GET /api/v1/pipelines/{id}/health
GET /api/v1/pipelines/health/batch?ids=uuid1,uuid2,...   // max 100
```

### Start / Stop

```
POST /api/v1/pipelines/{id}/start
POST /api/v1/pipelines/{id}/stop
```

- Start ปฏิเสธถ้ากล้อง **`is_active = false`**
- Start ส่ง **`camera_stream_url`** ไป worker **ครั้งเดียว** — แก้ URL กล้องแล้วต้อง Stop → Start ใหม่ (ดู [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md))

---

## 5. ไฟล์โค้ดหลัก (สำหรับนักพัฒนา)

| ส่วน | path |
|------|------|
| หน้ารายการ | `frontend/src/app/features/pipelines/pipeline-list.component.ts/html` |
| Dialog | `frontend/src/app/features/pipelines/pipeline-dialog.component.ts/html` |
| Helpers UI | `frontend/src/app/features/pipelines/pipeline-config-ui.ts` |
| Live thumb บน grid | `frontend/src/app/features/pipelines/pipeline-grid-live-thumb.component.ts` |
| Service | `frontend/src/app/core/services/pipeline.service.ts` |
| Export CSV | `frontend/src/app/core/services/export.service.ts` → `exportToCsv()` |
| API | `backend/app/api/v1/endpoints/pipelines.py` |
| Business logic | `backend/app/services/vision_service.py` |
| Tests | `backend/tests/test_pipelines.py`, `test_pipelines_bulk.py` |

---

## 6. แก้ปัญหาเบื้องต้น

| อาการ | แนวตรวจสอบ |
|-------|-------------|
| Stat chip ไม่ตรงจำนวนจริง | ตรวจว่า UI ใช้ `summary` จาก API ไม่ใช่ `items.length` ในหน้า |
| Start แล้ว error ทันที | Ping กล้อง, URL ถูกต้อง, กล้องเปิดใช้งาน, worker รันอยู่, GPU/queue ไม่เต็ม |
| ROI วาดบน grid เปล่า | จับ snapshot ที่หน้ากล้อง หรือกดจับเฟรมใน dialog |
| กล้อง browser จับเฟรม preview ไม่ได้ | ใช้ปุ่ม browser capture (getUserMedia) ไม่ใช่ worker preview |
| Bulk บางรายการล้มเหลว | ดู `errors[]` ใน response — รายการที่ล้มเหลวไม่หยุด batch ทั้งก้อน |
| แก้ URL กล้องแล้ว pipeline ยังสตรีม URL เก่า | Stop pipeline แล้ว Start ใหม่ |
| Duplicate แล้วสอง pipeline รันพร้อมกันบนกล้องเดียว | แถวใหม่เป็น stopped — Start เองเมื่อพร้อม; ระวัง sibling pipeline บน Live |

---

## 7. Smoke checklist (หลัง deploy / แก้ UX)

1. จาก `/app/cameras` กด chip ไปป์ไลน์ → แบนเนอร์ + รายการกรองถูกต้อง
2. Stat chip → กรอง → คลิกซ้ำ → All
3. ปุ่ม ROI → canvas มี snapshot → วาด rect/polygon → Save
4. เลือกหลายแถว → Bulk Stop → ยืนยัน toast
5. เลือกทั้งหน้า (หลาย page) → เลือกทั้งหมดตามตัวกรอง → Bulk Start
6. Duplicate → dialog เปิด → Save → รายการมี 2 แถว
7. Export CSV → เปิดไฟล์ใน Excel อ่านภาษาไทย/URL ได้
8. Start pipeline → `/app/live/:id` มีภาพ + client bbox overlay (บังคับ ON — ไม่มี toggle)

---

## 7.1 Live view — bounding box overlay

- **`bbox_overlay`** ถูกบังคับเป็น **`true`** ใน validation/save/start — ไม่มี toggle ใน pipeline dialog หรือหน้า Live
- Worker ส่ง JPEG สะอาด + metadata บน WebSocket; frontend วาดกรอบผ่าน **`app-bbox-overlay`** เมื่อ flag **`client_bbox_overlay`** เปิด
- Pipeline ที่รันอยู่ก่อนการเปลี่ยนแปลง (worker ยัง bake กรอบลง JPEG) → **Stop → Start** — banner `LIVE_VIEW.OVERLAY_RESTART_*`

---

## 8. เอกสารที่เกี่ยวข้อง

- [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) — snapshot, ping, auto-stop pipeline เมื่อแก้ URL
- [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) — ตาราง endpoint รวม pipelines
- [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md) — route และ component
- [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) — ลำดับงาน admin กล้อง → pipeline → live
- [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) — worker / pipeline ทั่วไป

**กฎสำหรับ IDE/AI:** `.cursor/rules/angular-frontend.mdc` (§ Pipelines page) · `.cursor/skills/ivap-full-stack/SKILL.md` (Pipelines checklist)
