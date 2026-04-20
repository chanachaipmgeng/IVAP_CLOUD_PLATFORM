# AI Vision Platform — Gap Analysis & Improvement Roadmap

> วิเคราะห์ ณ วันที่ 2026-04-20 | Docker build ✅ สำเร็จ

---

## สถานะปัจจุบัน (✅ เสร็จแล้ว)

| Phase | รายการสำคัญ |
|-------|-------------|
| Phase 1 | Pipeline DELETE, WebSocket race-fix, Dashboard calculation |
| Phase 2 | Pagination, Redis Cache, WS max retry |
| Phase 3 | Real-time pipeline status, Playback keyboard shortcuts + auto-play |
| Phase 4 | Events Bulk Actions, Camera TCP Ping / Online Status |

---

## 🎯 ช่องว่างที่ควรเพิ่มเติม

---

### 🔴 P0 — Critical (ทำก่อน, UX กระทบโดยตรง)

#### 1. Video Wall — Multi-layout Grid (1×1 / 2×2 / 3×3 / Custom)
**ปัญหา:** Hard-coded 4 slots เท่านั้น ไม่สามารถ monitor น้อยหรือมากกว่า 4 กล้องพร้อมกันได้  
**แนวทาง:**
- เพิ่ม `layoutMode = signal<'1x1'|'2x2'|'3x3'|'1+3'|'2+1'>('2x2')`
- Grid CSS ปรับตาม layout mode
- บันทึก layout preference ลง localStorage ร่วมกับ slot config
- ที่เหลือใน 3×3 grid ที่ยังไม่มี pipeline slot = placeholder สีเข้ม
- **Effort:** 1 วัน (Frontend only)

#### 2. Pipeline Scheduler — Time-Window UI
**ปัญหา:** Model `ai_config` รองรับ `schedule` แล้ว แต่ **ไม่มี UI** สำหรับตั้ง time-window  
**ปัจจุบัน:** Schedule ตั้งได้เฉพาะ JSON raw field ในฐานข้อมูล  
**แนวทาง:**
- เพิ่ม section ใน Pipeline Dialog: "Schedule (Active Hours)"
- Time picker: หรือ `from 08:00 to 22:00` + "Days of week" checkbox
- Backend: field `schedule_start`, `schedule_end`, `schedule_days` ใน `ai_config` JSONB
- Worker: check schedule ก่อน infer — หยุดอัตโนมัตินอกเวลา
- **Effort:** 2–3 วัน (Frontend + Worker logic)

#### 3. Notification Settings — Test Button + Channel Status
**ปัญหา:** ตั้งค่า webhook/LINE/email ได้แล้วแต่ **ไม่มีปุ่มทดสอบ** → ผู้ใช้ไม่รู้ว่า config ถูกต้องหรือไม่  
**แนวทาง:**
- เพิ่มปุ่ม "Test LINE Notify", "Test Webhook", "Test Email" ใน Settings
- Backend: `POST /settings/test-notification` รับ `{ channel: 'line'|'webhook'|'email' }` แล้ว send test message
- Response แสดง success/error + response time
- **Effort:** 1 วัน

---

### 🟠 P1 — High Impact (ทำในสัปดาห์ถัดไป)

#### 4. Dashboard — Real-time Alert Toast + Sound Toggle
**ปัญหา:** Video Wall มี alert sound แต่ Dashboard ไม่มี และไม่มีการแจ้ง notification เมื่อมี detection ใหม่  
**แนวทาง:**
- เพิ่ม `alertsEnabled = signal(true)` บน Dashboard
- subscribe WebSocket detection events → แสดง Toastr + optional sound
- เพิ่ม toggle button มุมบนขวา (bell icon on/off)
- **Effort:** 0.5 วัน

#### 5. Pipeline List — Worker Health Status Badge
**ปัญหา:** `status: 'running'` ใน DB แต่ **Worker อาจ crash** ไปแล้ว โดยไม่มีการแจ้ง  
**แนวทาง:**
- Backend: `GET /pipelines/{id}/health` → query Redis ว่า worker heartbeat ยังอยู่หรือไม่
- Worker: ส่ง heartbeat key `pipeline:health:{id}` ทุก 30s TTL 90s
- Frontend: แสดง badge "Running (healthy)" vs "Running (no heartbeat ⚠️)"
- **Effort:** 2 วัน (Worker + Backend + Frontend)

#### 6. Events — Real-time Incoming Toast + Live Counter
**ปัญหา:** Event list ไม่ refresh โดยอัตโนมัติเมื่อมี detection ใหม่ ต้อง reload หน้า  
**แนวทาง:**
- Subscribe WebSocket events → แสดง "X รายการใหม่ — กด Refresh" banner
- หรือ auto-prepend rows ใหม่ด้านบนตาราง (live mode toggle)
- **Effort:** 1 วัน

#### 7. AI Model — Model Performance Dashboard
**ปัญหา:** ไม่มีสถิติ per-model: จำนวน events, average confidence, top event types  
**แนวทาง:**
- Backend: `GET /ai-models/{id}/stats` → aggregate จาก events table
- Frontend: เพิ่ม Stats panel ใน Model detail
- แสดง: Total detections, Avg confidence, Top 5 event types, Events per day chart
- **Effort:** 2–3 วัน

---

### 🟡 P2 — Medium (ควรทำ แต่ไม่เร่งด่วน)

#### 8. Camera Map View — คลิกได้บน Floor Plan
**ปัญหา:** Model `Camera` มี `map_pos_x`, `map_pos_y` แต่ **ไม่มี Map UI**  
**แนวทาง:**
- เพิ่ม tab "Map View" ใน Camera List
- Upload floor plan image (per location)
- Drag-and-drop กำหนดตำแหน่งกล้องบน map
- คลิกที่ icon กล้อง → Preview stream inline
- **Effort:** 3–5 วัน

#### 9. Pipeline — Confidence Threshold Slider (Per-Pipeline Override)
**ปัญหา:** `ai_config.confidence_threshold` มีใน Pipeline แต่ UI ของ Pipeline Dialog ยังไม่มี slider  
**แนวทาง:**
- เพิ่ม slider 0–100% ใน Pipeline Dialog (Override company default)
- แสดง "Using company default (50%)" ถ้าไม่ได้ override
- Real-time preview ว่า threshold นี้จะ filter event ยังไง
- **Effort:** 1 วัน

#### 10. Analytics — Export by Date Range + Chart Types
**ปัญหา:** Analytics มี export แต่ยังไม่มี date range filter และ chart types เพิ่มเติม  
**แนวทาง:**
- เพิ่ม `DateRange picker` ใน Analytics header
- เพิ่ม chart types: Bar chart (event by hour), Heatmap (detection density by camera)
- Export chart ออกเป็น PNG/SVG
- **Effort:** 2 วัน

#### 11. Playback — Timeline Heatmap บน Scrubber
**ปัญหา:** Scrubber แบบ plain range slider ไม่บอกว่าช่วงเวลาไหนมี events เกิดขึ้น  
**แนวทาง:**
- overlay heatmap gradient บนสาย scrubber (สีแดง = มี event ช่วงนั้น)
- เมื่อ hover แสดง tooltip "2 events detected at 14:35"
- Data: เรียก `GET /cameras/{id}/recordings` + cross-reference กับ events ช่วงเดียวกัน
- **Effort:** 2–3 วัน

---

### 🟢 P3 — Low (Future Enhancement)

#### 12. Face Monitor — Known Person CRUD UI
**ปัญหา:** ระบบ Face Recognition รองรับ known faces แต่ **ไม่มี UI** สำหรับเพิ่ม/ลบ/แก้ไข  
**แนวทาง:**
- หน้า "Person Library" — รายชื่อ + ภาพตัวอย่าง
- Upload ภาพหน้าใหม่ → ส่งไป Train embedding
- **Effort:** 3–5 วัน (ขึ้นกับ Face model workflow)

#### 13. Audit Log — Activity History UI
**ปัญหา:** Model `AuditLog` มีในฐานข้อมูลแล้วแต่ **ไม่มีหน้า UI** แสดง  
**แนวทาง:**
- เพิ่มหน้า "Activity Log" ใน Settings หรือ Superadmin
- Filter by user, action type, date range
- **Effort:** 1 วัน

#### 14. Multi-Tenant — Company Usage Dashboard (Superadmin)
**ปัญหา:** Superadmin มีหน้า Tenant list แต่ **ไม่แสดง usage statistics** ต่อ tenant  
**แนวทาง:**
- Storage used, # cameras, # pipelines, # events (30d), API calls
- Alert เมื่อ tenant ใกล้ถึง quota limit
- **Effort:** 2 วัน

#### 15. Mobile Responsiveness — Video Wall & Dashboard
**ปัญหา:** Video Wall และ Dashboard ไม่ optimize สำหรับหน้าจอมือถือ  
**แนวทาง:**
- Video Wall: stack เป็น 1 column บน mobile, swipe เพื่อเปลี่ยน slot
- Dashboard: KPI cards เป็น grid 2x2 บน mobile
- **Effort:** 1–2 วัน

---

## 📊 Priority Matrix

```
Priority │ Effort   │ Feature
─────────┼──────────┼──────────────────────────────────────
P0 🔴   │ 1d       │ Video Wall Multi-layout
P0 🔴   │ 2-3d     │ Pipeline Scheduler UI
P0 🔴   │ 1d       │ Notification Test Button
P1 🟠   │ 0.5d     │ Dashboard Alert Toast + Sound Toggle
P1 🟠   │ 2d       │ Pipeline Worker Health Badge
P1 🟠   │ 1d       │ Events Real-time Refresh Banner
P1 🟠   │ 2-3d     │ AI Model Performance Stats
P2 🟡   │ 3-5d     │ Camera Map View (Floor Plan)
P2 🟡   │ 1d       │ Pipeline Confidence Slider (per-pipeline)
P2 🟡   │ 2d       │ Analytics Date Range + Chart Types
P2 🟡   │ 2-3d     │ Playback Timeline Heatmap
P3 🟢   │ 3-5d     │ Face Person Library CRUD
P3 🟢   │ 1d       │ Audit Log UI
P3 🟢   │ 2d       │ Superadmin Usage Dashboard
P3 🟢   │ 1-2d     │ Mobile Responsiveness
```

---

## 🤖 AI Model / Worker — ช่องว่างที่สำคัญ

| ช่องว่าง | ปัญหา | แนวทาง |
|---------|-------|--------|
| **Worker Crash Recovery** | ถ้า Worker crash ไม่มีการ restart อัตโนมัติ | ใช้ Docker `restart: always` + health check endpoint |
| **Model Hot-Reload** | การอัปเดต Model ต้อง restart Worker ทั้งหมด | Worker: watch Redis key `model:reload:{pipeline_id}` |
| **Confidence Calibration** | ไม่มี per-model threshold tuning UI | เพิ่ม slider ใน Pipeline dialog (P2 ข้อ 9) |
| **Batch Inference** | Worker ประมวลผลแบบ frame-by-frame ทุก frame | ใช้ skip_frames config เพื่อลด CPU/GPU load |
| **GPU Memory Management** | ไม่มี monitoring GPU memory ต่อ pipeline | เพิ่ม `GET /worker/stats` endpoint |
| **Model Version Control** | อัปโหลด model ใหม่ทับของเก่าได้เลย | เพิ่ม versioning: เก็บ rollback ได้ |

---

## 💡 Quick Wins (< 4 ชั่วโมง)

1. **Pipeline Confidence Slider** — เพิ่ม slider ง่ายๆ ใน Pipeline Dialog
2. **Dashboard Alert Toggle** — เพิ่ม bell button + subscribe WS detection events
3. **Events Live Refresh Banner** — แสดง "N รายการใหม่" banner เมื่อมี WS event
4. **Notification Test Button** — ปุ่มทดสอบ 1 ใบต่อ channel

> **แนะนำ:** เริ่มจาก Quick Wins ก่อน เพื่อ feedback loop ที่เร็วขึ้น แล้วค่อยทำ Video Wall + Pipeline Scheduler
