# Pipelines — `pipelines`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`pipelines`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/pipelines.png`  
**PPE P0:** ขั้นที่ 3 — **หัวใจ PPE**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `pipelines` |
| **Route** | `/app/pipelines` |
| **Role** | `tenant` |
| **Priority** | **P0** |
| **Layout shell** | `tenant-layout` (Live & Events group) |
| **Component หลัก** | `pipeline-list.component.ts` |
| **Dialog** | `PipelineDialogComponent` (lazy import, 3 ขั้น) · `PresetCameraSelectDialogComponent` (preset → กล้อง) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ผูก **กล้อง + โมเดล AI + ai_config** (cascade, ROI, schedule, event labels) แล้ว **start/stop** worker inference

**PPE:** สร้าง pipeline จาก preset `th_ppe_core` → person detection → helmet/vest cascade → เปิด dialog ROI อัตโนมัติ

---

## 3. โครงสร้าง UI

```
app-setup-checklist
app-page-header (title + Add primary)
app-kpi-grid + app-statistics-card (Running/Stopped/Error คลิกกรอง · Total แสดงอย่างเดียว)
ivap-filter-toolbar: search, location, ROI yes/no, schedule yes/no, saved views
ivap-page-toolbar: app-data-table-toolbar, view toggle, export CSV/Excel, preset menu
bulk bar (ivap-bulk-action--success/muted/danger): start/stop/duplicate/delete + clear
table | grid (live thumb สูงสุด 4 running ต่อหน้า — badge LIVE vs Snapshot)
#sharedPipeMenu (rowMenuContext signal — หนึ่ง mat-menu ร่วมทุกแถว)
```

**Pipeline dialog 3 ขั้น:**

1. กล้อง + โมเดล + cascade `ai_config.models[]` — ขั้นตรวจจับตั้ง `tracker` ได้; ขั้น `custom_logic` แก้ค่าตาม `config_schema` (เช่น `line`, `polygon`, `labels`) แล้วบันทึกกลับ `models[]`
2. Alerts — `event_label_mode`, `event_labels`, schedule
3. ROI — rect/polygon บน snapshot (ตั้งที่นี่เท่านั้น)

**Preset flow:** เมนูเทมเพลต → `PresetCameraSelectDialogComponent` (ค้นหา, protocol, connectivity, กล้อง inactive disabled, ชื่อ pipeline ไม่บังคับ) → `POST /from-preset` → เปิด dialog ขั้น ROI (`focusRoi: true`)

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| สร้างไปป์ไลน์ใหม่ | `data-testid="pipeline-add-btn"` | dialog ขั้น 1 |
| จากเทมเพลต | preset menu → dialog เลือกกล้อง | `POST /pipelines/from-preset` → dialog ROI |
| Start | ต่อแถว / bulk | API → `starting` → poll `GET /health` (**BYPASS_CACHE**) ทุก 3s สูงสุด 120s → ready เมื่อ `running`+heartbeat → `WORKER_READY` หรือ timeout |
| Start (กล้อง `browser`) | ต่อแถว | **ไม่ poll health** — worker flip `running` หลังเฟรมแรกซึ่งมาจากหน้า Live เท่านั้น → dialog `PIPELINES.BROWSER_START_TITLE` ชวนเปิด `/app/live/{id}` |
| Stop | ต่อแถว / bulk | API → `stopping` → worker confirm `stopped` (health monitor force-stop ถ้าค้าง >60s) |
| Restart | เมนู ⋮ / แถว error | stop แล้ว start ใหม่ (ถ้า running) |
| Live | คลิกแถว/การ์ด running | `/app/live/{pipelineId}` — เฉพาะ `isRowLiveReady()` (running + ไม่ transitioning) |
| ROI | ใน dialog ขั้น 3 / เมนู | บันทึก polygon ใน ai_config |
| Export | CSV/Excel | `ExportService`, max 500 rows ตาม filter |
| Select all matching | checkbox | bulk ตาม filter (สูงสุด 500 id) |
| KPI card | คลิก Running/Stopped/Error | กรองสถานะ; คลิกซ้ำ → All |

---

## 5. User flows

### PPE happy path

1. จากกล้องหรือ pipelines → สร้าง pipeline
2. **Preset:** เลือก `th_ppe_core` → dialog เลือกกล้อง → สร้าง → dialog ROI เปิดอัตโนมัติ
3. วาด ROI บริเวณทางเดิน (optional)
4. Start → รอ poll health จน worker ready (~30–120s)
5. เปิด Live stream → ตรวจ bbox PPE
6. Duplicate (เมนูหรือ bulk) สำหรับกล้องที่ 2

### Query deep-links

| Query | ผล |
|-------|-----|
| `?camera_id=` | กรอง/เน้นกล้อง + แบนเนอร์ |
| `?newPipelineCamera=` | เปิด dialog พร้อมกล้อง |
| `?prefill_algorithm=` | pre-fill algorithm |
| `?openRoi=1` | (legacy) เปิด dialog ROI ของ pipeline แรกของกล้อง |

---

## 6. ฟอร์ม / Validation

Dialog ซับซ้อน — ดู [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md)

Preset API body: `{ preset_code, camera_id, name? }`

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List + summary | `GET /pipelines?...` | `PipelineService.list` |
| Filters | `location_id`, `has_roi`, `has_schedule`, `status`, `camera_id`, `q`, `sort_by` | server-side |
| Presets | `GET /pipelines/presets` | `PipelineService.listPresets` |
| From preset | `POST /pipelines/from-preset` | `PipelineService.createFromPreset` |
| Start/Stop/Bulk | POST bulk + per-id | `PipelineService` |
| Health | `GET /pipelines/{id}/health`, batch | poll หลัง start — FE ต้อง `BYPASS_CACHE` |
| Live WS | WS `/stream/{id}` | `WebSocketService` (+ shared fanout ฝั่ง API) |

**Preset PPE:** `th_ppe_core` — person_detection → safety_helmet + `run_only_if_person_detected`

**Preset กฎอีเวนต์:** `people_counting` — person + `tracker: bytetrack` + กฎนับคน (ตั้งเส้นใน dialog หลังสร้าง). `smoking_identity` — person + smoking + face + กฎระบุคน; ถ้าไฟล์ `smoking_detection.pt` ยังไม่มี แถวยังถูกสร้างและน้ำหนักขั้นนั้นยังไม่พร้อม

---

## 8. Guards / Redirects

Tenant auth; sidebar highlight Pipelines เมื่ออยู่ `/app/live/:id`

---

## 9. Feature flags

`client_bbox_overlay` — มีผลที่ live stream ไม่ใช่ list  
`ENABLE_AI_STUDIO` ไม่กระทบหน้านี้

---

## 10. i18n

`PIPELINES.*`, `BULK.*`, preset names จาก API

---

## 11. Responsive

- Grid default บน viewport ≤639px ถ้าไม่มี `localStorage` `pipeline_view_mode`
- bulk toolbar wrap; filter แนวตั้ง ≤639px

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `pipelines.png` | ~1184×814 (#main-content) | KPI grid + filters (อัปเดต 2026-07-02) · รัน `scripts/product-hub-screenshots/retry-screens.mjs` กับ `IVAP_RETRY_IDS=pipelines` หลังแก้ layout |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| สร้างจาก preset PPE | ☑ | dialog กล้อง + ROI อัตโนมัติ |
| ROI วาดได้ | ☑ | |
| Start → worker ready (poll) | ☑ | ~30–120s |
| Error แสดง `last_error_message` + Restart | ☑ | |
| เปิด live จากแถว running | ☑ | ไม่เปิดขณะ starting |
| Bulk/export/duplicate ไม่ regression | ☑ | |
| กรอง location / ROI / schedule | ☑ | API + saved views |

---

## 14. Known gaps / backlog

- Excel export — มีแล้ว นอก CSV
- Product Hub snapshot อาจ stale จนกว่าจะรัน capture script
- เอกสาร ROI เต็ม: [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md)
- ขั้น cascade ที่เป็น `custom_logic` แสดงฟอร์มตาม `config_schema` และบันทึก `line` / `polygon` / `min_count` / `labels` รวม `tracker` ของขั้นตรวจจับ
- อัลกอริทึมที่ `runtime_ready=false` ไม่ถูกเสนอในรายการเลือก รวมรายการ YOLO ที่บริษัทยังไม่มีไฟล์น้ำหนัก (ผูก `algorithm_code` ให้โมเดลเพื่อเปิดใช้) และ `custom_logic` ที่ยังไม่มีปลั๊กอิน
