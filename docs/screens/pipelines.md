# Pipelines — `pipelines`

**อัปเดต:** 2026-06-16  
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
| **Dialog** | `PipelineDialogComponent` (lazy import, 3 ขั้น) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ผูก **กล้อง + โมเดล AI + ai_config** (cascade, ROI, schedule, event labels) แล้ว **start/stop** worker inference

**PPE:** สร้าง pipeline จาก preset `th_ppe_core` → person detection → helmet/vest cascade

---

## 3. โครงสร้าง UI

```
app-setup-checklist
header + stat chips (Running/Stopped/Error จาก summary API)
toolbar: search, sort, status filter, saved views, view toggle
bulk bar: start/stop/delete, export CSV/Excel, duplicate
table | grid (live thumb สูงสุด 4 running)
actions ต่อแถว: edit, start/stop, live, duplicate, delete
Menus: สร้างใหม่, จากเทมเพลต (presets), export
```

**Pipeline dialog 3 ขั้น:**

1. กล้อง + โมเดล + cascade `ai_config.models[]`
2. Alerts — `event_label_mode`, `event_labels`, schedule
3. ROI — rect/polygon บน snapshot (ตั้งที่นี่เท่านั้น)

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| สร้างไปป์ไลน์ใหม่ | `data-testid="pipeline-add-btn"` | dialog ขั้น 1 |
| จากเทมเพลต | preset menu → `openPresetDialog` | `POST /pipelines/from-preset` |
| Start/Stop | ต่อแถว / bulk | worker queue |
| Live | ไอคอน | `/app/live/{pipelineId}` |
| ROI | ใน dialog ขั้น 3 | บันทึก polygon ใน ai_config |
| Export | CSV/Excel | `ExportService`, max 500 rows |
| Select all matching | checkbox | bulk ตาม filter |

---

## 5. User flows

### PPE happy path

1. จากกล้องหรือ pipelines → สร้าง pipeline
2. **Preset:** เลือก `th_ppe_core` (หรือเทมเพลต PPE ในเมนู) + เลือก camera_id
3. (Optional) วาด ROI บริเวณทางเดิน
4. Start → รอ status **running** (~30–120s)
5. เปิด Live stream → ตรวจ bbox PPE
6. Duplicate สำหรับกล้องที่ 2

### Query deep-links

| Query | ผล |
|-------|-----|
| `?camera_id=` | กรอง/เน้นกล้อง |
| `?newPipelineCamera=` | เปิด dialog พร้อมกล้อง |
| `?prefill_algorithm=` | pre-fill algorithm |

---

## 6. ฟอร์ม / Validation

Dialog ซับซ้อน — ดู [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md)

Preset API body: `{ preset_code, camera_id, name? }`

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List + summary | GET `/pipelines`, summary chips | `PipelineService` |
| Presets | GET `/pipelines/presets` | `PipelineService.listPresets` |
| From preset | POST `/pipelines/from-preset` | `PipelineService.createFromPreset` |
| Start/Stop/Bulk | POST bulk endpoints | `PipelineService` |
| Health batch | GET health | ใน list refresh |
| Live WS | WS `/stream/{id}` | `WebSocketService` |

**Preset PPE:** `th_ppe_core` — person_detection → safety_helmet + `run_only_if_person_detected`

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

Grid 1–2 col บนมือถือ; bulk toolbar wrap; filter แนวตั้ง ≤639px

---

## 12. Screenshots

`pipelines.png` — แสดง chips + อย่างน้อย 1 pipeline running ถ้า seed รองรับ

---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| สร้างจาก preset PPE | ☑ | `th_ppe_core` |
| ROI วาดได้ | ☑ | |
| Start → running | ☑ | ~30–120s |
| เปิด live จากแถว | ☑ | |
| Bulk/export ไม่ regression | ☑ | |
| ปุ่มเทมเพลตภาษาไทย | ☑ | ui-audit r2 |

---

## 14. Known gaps / backlog

- `openPresetDialog` ยังใช้ `prompt()` เลือก camera — ควร dialog เต็มรูปแบบ (UX backlog)
- Excel export — มีแล้ว นอก CSV
- เอกสาร ROI เต็ม: [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md)
