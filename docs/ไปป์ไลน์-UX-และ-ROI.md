# ไปป์ไลน์ — หน้ารายการ UX, Bulk, ROI และ Snapshot

เอกสารนี้อธิบายหน้า **`/app/pipelines`** ใน IVAP ตั้งแต่การเชื่อมกับหน้ากล้อง การกรอง/สรุปสถานะ การทำงานเป็นกลุ่ม (bulk) การทำสำเนา การส่งออก CSV/Excel และการตั้ง **ROI (โซนตรวจจับ)** ใน dialog — **อัปเดต 2026-07-02** (KPI grid, start health poll, preset→ROI, filters ใหม่, shared menu, bulk duplicate, restart)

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

### 2.1 สรุปสถานะ (KPI grid)

- ใช้ **`app-kpi-grid`** + **`app-statistics-card`** แทน stat chips แบบเก่า
- ตัวเลข **Running / Stopped / Error** มาจาก **`summary`** ใน API (`GET /pipelines`) — **ไม่ใช่**การนับเฉพาะแถวในหน้าปัจจุบัน
- **คลิกการ์ด Running/Stopped/Error** (wrapper **`ivap-kpi-filter-btn`**) → กรองตามสถานะ; **คลิกซ้ำ** → กลับเป็น All
- การ์ด **Total** แสดงอย่างเดียว (ไม่ toggle filter)
- มี badge **Live / Connecting** แสดงสถานะ WebSocket อัปเดตสถานะ pipeline

### 2.2 มุมมองตาราง / การ์ด

| รายการ | รายละเอียด |
|--------|-------------|
| **มุมมองเริ่มต้น** | ตาราง (`localStorage` **`pipeline_view_mode`**) — **grid เป็นค่าเริ่มต้นบน ≤639px** ถ้ายังไม่เคยบันทึก preference |
| **ตาราง** | คอลัมน์ปรับได้ผ่าน **`app-data-table-toolbar`**; checkbox เลือกหลายแถว; ชื่อหลักจาก **`primaryLabel()`** (`display_name` → `name` → `camera → model`) |
| **การ์ด (grid)** | snapshot จาก **`cameras.preview_image_url`**; pipeline **running** สูงสุด **4 รายการต่อหน้า** แสดง mini live (WebSocket JPEG) — ที่เหลือ badge **Snapshot** + tooltip (ขีด WS 4 pipeline) |
| **Skeleton** | แยกแบบ line (ตาราง) vs card (grid) — ใช้ **`app-empty-state`** / **`app-skeleton-loader`** |

### 2.3 ตัวกรองและ Empty state

- **ค้นหา** — ชื่อ pipeline / กล้อง / โมเดล (debounce 300 ms)
- **สถานะ** — All / Running / Stopped / Error (KPI card หรือ saved view)
- **สถานที่** — `location_id` (dropdown จาก locations API)
- **ROI** — ทั้งหมด / มี ROI / ไม่มี ROI → query `has_roi=true|false`
- **Schedule** — ทั้งหมด / มี / ไม่มี → query `has_schedule=true|false`
- **กรองกล้อง** — จาก `?camera_id=` หรือเมนู ⋮ → Filter by camera
- **Saved views** — รวม filter ใหม่ทั้งหมด
- **Empty state** แยก 3 กรณี: ไม่มี pipeline เลย / ไม่มี pipeline ของกล้องนี้ / ไม่ตรง filter — ใช้ **`app-empty-state`**

### 2.4 แถว / การ์ด — การกระทำหลัก

| การกระทำ | พฤติกรรม |
|----------|----------|
| **Start** | ไม่ optimistic `running` — ตั้ง `transitionById: starting` → toast ส่งคำสั่ง → poll **`GET /pipelines/{id}/health`** ทุก **3s** สูงสุด **120s** → `WORKER_READY` หรือ `START_WORKER_TIMEOUT` |
| **Stop** | `transitionById: stopping` จน refresh |
| **Restart** | เมนู ⋮ / แถว error — stop แล้ว start ใหม่ (ถ้ายัง running) |
| **คลิกแถว/การ์ด running** | ไป **`/app/live/:id`** เฉพาะ **`isRowLiveReady()`** (running + ไม่ transitioning) |
| **ROI** (`crop_free`) | เปิด **`PipelineDialogComponent`** ขั้น 3 (`focusRoi: true`) |
| **Error** | แสดง **`last_error_message`** ผ่าน `errorDetail()` |
| **Stream URL** | ตัดข้อความ + ปุ่มคัดลอก |
| **Chip** | ROI, Schedule, FPS จาก `ai_config` |
| **Worker health** | badge เมื่อ running — จาก **`GET /pipelines/health/batch`** + WS |
| **เมนู ⋮** | **`#sharedPipeMenu`** + **`rowMenuContext`** signal (หนึ่ง menu ร่วม — แก้ mat-menu ref collision ใน `@for`) — Live, ROI, Restart, กรองกล้อง, duplicate, คัดลอก URL, ลบ |

### 2.5 Bulk (หลายรายการ)

1. เลือก checkbox บนแถว / การ์ด
2. เลือกทั้งหน้า → ถ้ามีหลายหน้า จะมีลิงก์ **「เลือกทั้งหมด N pipeline ตามตัวกรอง」** (สูงสุด **500** id)
3. แถบ bulk: **Start / Stop / Duplicate / Delete** + ล้างการเลือก — ปุ่มใช้ **`ivap-bulk-action--success|muted|danger`**
4. API: **`POST /api/v1/pipelines/bulk-{start|stop|delete}`** — body `{ "pipeline_ids": ["uuid", ...] }` สูงสุด **100 id ต่อคำขอ**; UI แบ่ง chunk อัตโนมัติ
5. ลบหลายรายการ → **`ConfirmDialogComponent`** (แจ้งถ้ามี pipeline ที่ยัง running)

### 2.6 ทำสำเนา (Duplicate)

- เมนู ⋮ → **ทำสำเนา** หรือปุ่ม **Duplicate** ใน bulk bar
- API: **`POST /api/v1/pipelines/{id}/duplicate`** → แถวใหม่ **stopped** คัดลอก `camera_id`, `model_id`, `ai_config`
- หลังสำเร็จ → เปิด **dialog แก้ไข** ทันที (ปรับ config แล้ว Save)

### 2.7 ส่งออก CSV / Excel

- ปุ่ม **ส่งออก CSV** และ **Excel** ใน **`ivap-page-toolbar`** (แยกจาก filter row)
- ดาวน์โหลดแถวตาม **ตัวกรองปัจจุบัน** สูงสุด **500** แถว
- คอลัมน์: id, camera, model, status, protocol, stream_url, location, roi, schedule, fps, created_at
- CSV: UTF-8 BOM — เปิดใน Excel ได้

### 2.8 Preset จากเทมเพลต

- เมนู preset → **`PresetCameraSelectDialogComponent`** (`APP_M3_DIALOG_DEFAULTS`, host `ivap-m3-native`)
- Dialog: ค้นหากล้อง, แสดง protocol/connectivity, **กล้อง `is_active=false` เลือกไม่ได้**, ชื่อ pipeline optional
- `GET /pipelines/presets` คืน **`catalog_ready`** — ถ้า `false` (เช่น `th_ppe_plus` จนกว่า weights เข้า `PLATFORM_MODEL_CATALOG`) เมนู disable + tooltip; `POST /from-preset` ตอบ 400
- Preset `people_counting` สร้างขั้น person พร้อม `tracker: bytetrack` และกฎนับคน เส้นนับตั้งใน dialog หลังสร้าง
- Preset โรงงานใช้โมเดลพื้นฐาน `yolov8n` ไม่ต้องเทรนเพิ่ม (โมเดลพื้นฐาน**ไม่รู้จักรถโฟล์คลิฟต์**):

  | `preset_code` | แจ้งเตือนเมื่อ | ต้องปรับหลังสร้าง |
  |---|---|---|
  | `factory_restricted_area` | มีคนในโซน (`pedestrian_intrusion`) | วาด ROI — ถ้าไม่วาดจะเฝ้าทั้งภาพ |
  | `factory_vehicle_zone` | มีรถในโซน (`vehicle_intrusion`) | วาด ROI — ถ้าไม่วาดจะเฝ้าทั้งภาพ |
  | `factory_person_vehicle` | คนอยู่ใกล้รถ (`human_vehicle_anticollision`) | `min_distance_pixels` (200) ตามมุมกล้อง เพราะวัดเป็นพิกเซลระหว่างกึ่งกลางกรอบ รถคันใหญ่ในภาพต้องเพิ่มค่า |
  | `factory_still_worker` | คนแทบไม่ขยับ 60 วินาที (`prolonged_stillness`) — ไม่ใช่การตรวจจับการล้ม | `min_seconds`, `max_move_pixels`; เลี่ยงจุดที่นั่งทำงาน |
  | `factory_loading_bay` | ไม่สวมหมวก (`safety_helmet`) หรือคนใกล้รถ | ใช้ `th_ppe_core` เพิ่ม; ปรับระยะเหมือนข้างบน |
- Preset `smoking_identity` สร้างขั้น person, smoking, face และกฎระบุคนที่สูบบุหรี่
- หลัง **`POST /from-preset`** → toast → **`openDialog(created, { focusRoi: true })`** เปิดขั้น ROI ทันที
- **ไม่ใช้** `prompt()` เลือก camera อีกต่อไป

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
  &location_id=<uuid>
  &has_roi=true|false
  &has_schedule=true|false
  &sort_by=camera_name|status|model_name|created_at|stream_url
  &sort_dir=asc|desc

Response:
{
  "items": [ PipelineResponse, ... ],
  "total": 42,
  "summary": { "running": 5, "stopped": 35, "error": 2, "total": 42 }
}
```

`summary` นับตาม filter **ยกเว้น** `status` (ใช้แสดง KPI cards ขณะกรองสถานะ)

`PipelineResponse` รวม **`last_error_message`**, **`last_error_at`** สำหรับแถว error + ปุ่ม Restart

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
| หน้ารายการ | `frontend/apps/frontend/src/app/features/pipelines/pipeline-list.component.ts/html` |
| Preset dialog | `frontend/apps/frontend/src/app/features/pipelines/preset-camera-select-dialog.component.ts` |
| Dialog | `frontend/apps/frontend/src/app/features/pipelines/pipeline-dialog.component.ts/html` |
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
| KPI ไม่ตรงจำนวนจริง | ตรวจว่า UI ใช้ `summary` จาก API ไม่ใช่ `items.length` ในหน้า |
| Start แล้ว status running แต่ Live ยังไม่มีภาพ | รอ poll health จน toast `WORKER_READY` — อย่า optimistic running ก่อน worker พร้อม |
| Start timeout 120s | ตรวจ worker log, ping กล้อง, GPU/queue, `last_error_message` บนแถว |
| Start แล้ว error ทันที | Ping กล้อง, URL ถูกต้อง, กล้องเปิดใช้งาน, worker รันอยู่ |
| ROI วาดบน grid เปล่า | จับ snapshot ที่หน้ากล้อง หรือกดจับเฟรมใน dialog |
| กล้อง browser จับเฟรม preview ไม่ได้ | ใช้ปุ่ม browser capture (getUserMedia) ไม่ใช่ worker preview |
| Bulk บางรายการล้มเหลว | ดู `errors[]` ใน response — รายการที่ล้มเหลวไม่หยุด batch ทั้งก้อน |
| แก้ URL กล้องแล้ว pipeline ยังสตรีม URL เก่า | Stop pipeline แล้ว Start ใหม่ |
| Duplicate แล้วสอง pipeline รันพร้อมกันบนกล้องเดียว | แถวใหม่เป็น stopped — Start เองเมื่อพร้อม; ระวัง sibling pipeline บน Live |

---

## 7. Smoke checklist (หลัง deploy / แก้ UX)

1. จาก `/app/cameras` กด chip ไปป์ไลน์ → แบนเนอร์ + รายการกรองถูกต้อง
2. KPI card Running → กรอง → คลิกซ้ำ → All
3. Preset `th_ppe_core` → dialog เลือกกล้อง → สร้าง → dialog ROI เปิดอัตโนมัติ
4. ปุ่ม ROI → canvas มี snapshot → วาด rect/polygon → Save
5. Start → รอ toast worker ready → คลิกแถว → Live มีภาพ
6. แถว error แสดงข้อความจริง + Restart ได้
7. เลือกหลายแถว → Bulk Stop / Duplicate → ยืนยัน toast
8. กรอง location / ROI / schedule → ผลตรง API
9. Export CSV + Excel → เปิดใน Excel อ่านภาษาไทย/URL ได้
10. Start pipeline → `/app/live/:id` มีภาพ + client bbox overlay (บังคับ ON — ไม่มี toggle)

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
