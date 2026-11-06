# Face Monitor — `face-monitor`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`face-monitor`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/face-monitor.png`  
**Priority:** **P2** (ไม่ใช่ PPE journey — ซ่อนจาก sidebar PPE starter)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `face-monitor` |
| **Route** | `/app/face-monitor` |
| **Role** | `tenant` |
| **Layout shell** | `tenant-layout` |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/face-monitor/face-monitor.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

มอนิเตอร์ pipeline ใบหน้า (InsightFace / face_recognition) — สตรีมสด + log การจดจำ known/unknown

**PPE starter:** ไม่แสดงใน sidebar หลัก — ใช้เมื่อ tenant เปิด face module

**ต่างจาก [live-stream](./live-stream.md):** เฉพาะ face pipeline + event log ด้านข้าง + filter known/unknown

---

## 3. โครงสร้าง UI

```
header: title, pipeline select, fullscreen, screenshot
empty banner (no face pipelines running)
browser feed warning (ถ้า protocol browser แต่ไม่มี feed id)
app-kpi-grid (3): total faces, known, unknown
grid lg:3
├── col-span-2: app-media-player (WS canvas / WebRTC)
│   optional browser ingest strip
│   overlay: REC, last frame, known/unknown counts
└── col-span-1: event log panel
    mat-button-toggle: all | known | unknown
    scroll list (max 100) + clear
```

**Pipeline filter:** `model_type` ∈ `insightface`, `face_recognition`, `face` หรือ cascade models — **running** เท่านั้น

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Pipeline select | เปลี่ยน | reset frames; auto WebRTC ถ้า MediaMTX ON |
| Fullscreen | ปุ่ม | `MediaPlayerComponent.toggleFullscreen` |
| Screenshot | ปุ่ม | download PNG จาก canvas |
| Event filter | toggle | `filteredFaceEvents` |
| Clear log | icon | ล้าง local list |
| WebRTC error | player | fallback WS + toast |

---

## 5. User flows

### Happy path

1. เปิด `/app/face-monitor` (direct URL หรือ nav ถ้าเปิด feature)
2. เลือก pipeline face ที่ running
3. ดูสตรีม + bbox (ถ้า `client_bbox_overlay` ON)
4. WS `face_recognition` → แถวใน log (known สีเขียว / unknown แดง)

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี face pipeline running | `FACE_MONITOR.NO_FACE_PIPELINES` |
| Event จาก pipeline อื่น | filter ตาม pipeline ที่เลือก |
| Browser camera ไม่มี feed | warning banner |
| ไม่มี frame ยัง | screenshot disabled |

---

## 6. ฟอร์ม / Validation

mat-select pipeline — auto-select pipeline แรกที่ eligible

---

## 7. API / Services

| การกระทำ | ช่องทาง | Service |
|----------|---------|---------|
| Pipeline list | GET `/pipelines` | `PipelineService.list` |
| Live stream | WS `/pipeline/{id}` หรือ WHEP | `MediaPlayerComponent` |
| Face events | WS `/events` type `face_recognition` | `WebSocketService.connectEvents` |
| System features | GET features | `SystemFeaturesService` (WebRTC, bbox) |

---

## 8. Guards / Redirects

Tenant guards — ไม่ redirect

---

## 9. Feature flags

| เงื่อนไข | ผล |
|----------|-----|
| `mediamtx_publish` | default WebRTC เมื่อรองรับ |
| `client_bbox_overlay` | bbox บน WS canvas |
| Sidebar visibility | PPE starter อาจซ่อน route |

---

## 10. i18n

Prefix `FACE_MONITOR.*`, `LIVE_VIEW.*` (fullscreen, screenshot, frames)

---

## 11. Responsive

Header stack mobile; player 1 col → log ด้านล่าง; KPI 3 cols ย่อบนมือถือ

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `face-monitor.png` | ~1184×814 (#main-content) | ต้องมี face pipeline running ใน seed (optional) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Pipeline select running only | ☑ | |
| WS face_recognition ใน log | ☐ | ต้อง face worker |
| Known/unknown filter | ☑ | |
| WebRTC fallback | ☑ | |
| PPE sidebar ซ่อน | ☐ | tenant config |

---

## 14. Known gaps / backlog

- ไม่มี deep-link จาก events face mode
- Enrollment อยู่ที่ Users / AI Studio — ไม่ใช่หน้านี้
- Log เก็บ client-side สูงสุด 100 — ไม่ persist
