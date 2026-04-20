# AI Vision Platform — Gap Analysis & Improvement Roadmap

> วิเคราะห์ ณ วันที่ 2026-04-20 | Docker build ✅ สำเร็จ  
> **Sync กับโค้ด:** อัปเดต 2026-04-20 — แยกรายการที่ทำแล้ว / ยังขาด / ขอบเขตเปลี่ยน  
> **Backend tests:** รัน `cd backend && pytest tests` — ชุดปัจจุบัน **~131** tests ผ่าน (รวม settings test-notification, pipeline health, AI model stats, superadmin company usage, assertion `GET /cameras` = `{items,total}`)

---

## สถานะปัจจุบัน (✅ เสร็จแล้ว)

| Phase | รายการสำคัญ |
|-------|-------------|
| Phase 1 | Pipeline DELETE, WebSocket race-fix, Dashboard calculation |
| Phase 2 | Pagination, Redis Cache, WS max retry |
| Phase 3 | Real-time pipeline status, Playback keyboard shortcuts + auto-play |
| Phase 4 | Events Bulk Actions, Camera TCP Ping / Online Status |

---

## Sync กับโค้ดจริง (ลดความซ้ำซ้อนในแผน)

| หัวข้อใน gap เดิม | สถานะจริง |
|-------------------|-----------|
| **Pipeline Scheduler UI (P0 #2)** | ✅ มีใน Pipeline Dialog (วัน + เวลา) + `ai_config.schedule` + worker `is_within_schedule()` — polish ที่เหลือ: timezone/copy ถ้าต้องการ |
| **Analytics date range (P2 #10 บางส่วน)** | ✅ มี Last 7/30/90 + Custom Range + datepicker + export กราฟ PNG — ยังขาด: chart type เพิ่ม |
| **Audit Log UI (P3 #13)** | ✅ Superadmin → Audit Logs — ถ้าต้องการใน Settings สำหรับ tenant admin = ขอบเขตใหม่ |
| **E-Map / floor plan (P2 #8 บางส่วน)** | ✅ + คลิกจุดกล้องเปิดพรีวิวสตรีม — ยังขาด: drag จัดตำแหน่งบนแผนที่ (ถ้าต้องการ) |
| **Confidence threshold (P2 #9 บางส่วน)** | ✅ Slider + เปอร์เซ็นต์ + ข้อความ default จาก Settings (`ai_default_config`) |
| **Worker / pipeline heartbeat** | ✅ process heartbeat + **per-pipeline** Redis + badge health ในรายการ pipeline |

---

## ช่องว่างที่ควรเพิ่มเติม (ยังทำหรือทำไม่ครบ)

---

### P0 — Critical

#### 1. Video Wall — Multi-layout Grid (1×1 / 2×2 / 3×3)
**ปัญหา:** เดิม hard-coded 4 slots  
**แนวทาง:** `layoutMode`, grid 1/4/9, localStorage รวม slot + placeholder ช่องว่าง  
**Effort:** ~1 วัน (Frontend)

#### 2. Pipeline Scheduler — (ปิด: มี UI + Worker แล้ว)
ดูตาราง Sync ด้านบน

#### 3. Notification Settings — Test Button + Channel Status
**ปัญหา:** ไม่มีปุ่มทดสอบ  
**แนวทาง:** `POST /settings/test-notification` + ปุ่มต่อ channel + response time  
**Effort:** ~1 วัน

---

### P1 — High Impact

#### 4. Dashboard — Real-time Alert Toast + Sound Toggle
Video Wall มีเสียงแล้ว; Dashboard ต้องการ toastr + เสียง + bell toggle บน WS detection

#### 5. Pipeline List — Per-pipeline Health Badge
`GET /pipelines/{id}/health` + Redis `ai_vision:pipeline_heartbeat:{id}` + badge UI

#### 6. Events — Live Refresh Banner / Live Mode
Subscribe WS + แบนเนอร์หรือ prepend แถวใหม่

#### 7. AI Model — Performance Stats
`GET /ai-models/{id}/stats` + แผงใน model detail

---

### P2 — Medium

#### 8. Camera Map — คลิก preview + drag บนแผนที่ (ต่อจาก E-Map)

- **ทำแล้ว:** คลิก marker บน E-Map → dialog พรีวิวสตรีม
- **ยังขาด:** drag จุดบนแผนที่ (วันนี้ตั้งตำแหน่งผ่านฟอร์มกล้อง)

#### 9. Pipeline — Confidence Slider + ค่า default บริษัท

- **ทำแล้ว:** `mat-slider` + เปอร์เซ็นต์ + โหลดค่า default จาก company settings

#### 10. Analytics — Chart types / Export chart PNG

- **ทำแล้ว:** ปุ่ม Export กราฟเป็น PNG ราย chart ในหน้า Analytics (`exportChartsPng`) — ยังขยาย “chart type เพิ่ม” ได้ตามผลิตภัณฑ์

#### 11. Playback — Timeline heatmap บน scrubber

---

### P3 — Low

#### 12. Face — Person Library (ขอบเขตที่ใช้ในโค้ดวันนี้)

- **User enroll (ที่มีอยู่):** embedding ผูกกับ **บัญชี User** ในบริษัท — ลงทะเบียนใบหน้าผ่าน `/app/users` / Face enroll dialog เท่านั้น
- **Person Library แบบ “คนนอกระบบ user”:** ยัง **ไม่มี** ตาราง/โมเดลแยก — ถ้าต้องการต้องออกแบบ entity + สิทธิ์ใหม่
- **UX:** มีข้อความอธิบายขอบเขตใน Face enroll dialog ให้สอดคล้องกับข้อด้านบน

#### 13. Audit — (Superadmin มีแล้ว) Tenant Activity ใน Settings = ขอบเขตใหม่

#### 14. Superadmin — Company Usage Dashboard

- **ทำแล้ว:** `GET /superadmin/companies/{id}/usage` (กล้อง / pipeline ผ่านกล้อง / events 30 วัน) + เปิดจากเมนูบริษัทใน Company Management

#### 15. Mobile — Video Wall & Dashboard responsive

- **ทำแล้ว (บางส่วน):** padding / max-height แถบ events บน Video wall และ padding หน้า Dashboard/Analytics บนจอแคบ — ปรับจูนเพิ่มได้ตามอุปกรณ์จริง

---

## Priority Matrix (ปรับหลัง sync)

```
Priority │ Effort   │ Feature
─────────┼──────────┼──────────────────────────────────────
P0       │ 1d       │ Video Wall Multi-layout
P0       │ ~1d      │ Notification Test API + UI
P1       │ 0.5d     │ Dashboard Alert Toast + Sound Toggle
P1       │ 2d       │ Pipeline Per-pipeline Health
P1       │ 1d       │ Events Live Banner / Mode
P1       │ 2-3d     │ AI Model Performance Stats
P2       │ 2-4d     │ E-Map click + drag polish
P2       │ 1d       │ Confidence Slider UX
P2       │ 1-2d     │ Analytics chart PNG + types
P2       │ 2-3d     │ Playback Timeline Heatmap
P3       │ …        │ Face library scope / Usage / Mobile
```

---

## AI Model / Worker — ช่องว่างที่สำคัญ

| ช่องว่าง | ปัญหา | แนวทาง |
|---------|-------|--------|
| **Worker Crash Recovery** | crash ไม่ restart | Docker `restart: always` + health check |
| **Model Hot-Reload** | restart worker ทั้งหมด | Redis `model:reload:{pipeline_id}` |
| **Confidence Calibration** | tuning UI | Slider ใน Pipeline dialog |
| **Batch Inference** | ทุก frame | `skip_frames` |
| **GPU Memory** | ไม่ monitor | `GET /worker/stats` |
| **Model Versioning** | ทับไฟล์เก่า | versioning + rollback |

---

## Quick Wins

1. Notification Test Button  
2. Dashboard Alert Toggle + toast + sound  
3. Events Live Refresh Banner  
4. Pipeline Confidence Slider (ต่อจากช่องตัวเลข)

> **แนะนำ:** Quick wins ก่อน แล้ว Video Wall layout + pipeline health + model stats
