# หน้า Portal ทดสอบ AI (วิดีโอ / ภาพ)

เอกสารอ้างอิงเส้นทาง Angular, บริการ HTTP และ API ฝั่ง `IVAP_SERVICE` สำหรับหน้าทดสอบที่ส่งเฟรม/รูปไป inference แบบ JWT

**Base API (จาก `environment.apiUrl`):** โดยทั่วไป `/api/v1` — เส้นทางด้านล่างเป็น suffix ต่อท้าย

---

## สรุปเป็นตาราง

| หน้า Portal | Route | คอมโพเนนต์ (โฟลเดอร์) | บริการ Angular | Endpoint หลัก (หลัง `/api/v1`) | หมายเหตุ |
|-------------|-------|------------------------|-----------------|--------------------------------|-----------|
| PPE | `/portal/ppe-detection` | `IVAP_WEB/src/app/features/portal/safety-group/ppe-detection/` | `PPEDetectionService` | `POST .../ppe/detect` | เรียลไทม์จากกล้อง, overlay HTML, สถิติจาก backend |
| ควัน / ไฟ | `/portal/smoke-fire-test` | `.../video-analytics-group/smoke-fire-test/` | `SmokeFireTestService` | `POST .../ai-models/hazards/detect` หรือ WebSocket `hazard_frame` | ตัวเลือก WS / HTTP; รวม `models/smoke_detection/detect` ได้ |
| สูบบุหรี่ | `/portal/smoking-detection-test` | `.../video-analytics-group/smoking-detection-test/` | `SmokingDetectionTestService` | `POST .../ai-models/smoking/detect` | HTTP เท่านั้น; ผลใน `violations[]` |
| การล้ม | `/portal/fall-detection-test` | `.../video-analytics-group/fall-detection-test/` | `FallDetectionTestService` | `POST .../ai-models/fall/detect` | HTTP เท่านั้น; ผลใน `violations[]` (เช่น `type: fall_detection`) |

---

## เมนู (Sidebar)

กำหนดใน `IVAP_WEB/src/app/features/portal/portal-layout/portal-layout.component.ts`:

- **PPE Detection** → `/portal/ppe-detection` (กลุ่ม monitoring-style)
- **ทดสอบควัน/ไฟ**, **ทดสอบสูบบุหรี่** และ **ทดสอบการล้ม** → ภายใต้ **Video Analytics** (สิทธิ์ `ai.view` ตามรายการในไฟล์)

---

## ลงทะเบียน Route

`IVAP_WEB/src/app/features/portal/portal.routes.ts` (`PORTAL_CHILDREN`) — lazy `loadComponent` ตาม path ด้านบน (โหลดผ่าน `app.routes.ts`)

---

## คำขอ / คำตอบ (ย่อ)

- รูปแบบคำขอตรงกับ `DetectionRequest` ใน backend: ฟิลด์ **`imageData`** (camelCase) หรือ `image_data` (รองรับทั้งคู่)
- **ควัน/ไฟ (hazards):** ตอบ `hazards[]` (ประเภท `smoke_detection` / `fire_detection` ฯลฯ)
- **สูบบุหรี่:** ตอบ `violations[]` (เช่น `type: smoking_violation`, `detection.bbox`)
- **การล้ม:** ตอบ `violations[]` (เช่น `type: fall_detection`, `detection.bbox`)

รายละเอียดสัญญารวม: [`FEATURE_CATALOG_IVAP_INTEGRATION.md`](FEATURE_CATALOG_IVAP_INTEGRATION.md)

---

## WebSocket (เฉพาะควัน/ไฟ)

อ่าน [`VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md`](VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md) — หน้า smoking **ไม่** ใช้ WS ในปัจจุบัน

---

## โมเดลและไฟล์อ้างอิง

| โมเดล | Path น้ำหนัก (ค่าเริ่มต้น) | เอกสารใน repo |
|--------|---------------------------|----------------|
| PPE | `models/ppe_detection.pt` | `IVAP_SERVICE/docs/guides/PPE_*` |
| Smoke/Fire | `models/smoke_detection.pt` | `IVAP_SERVICE/dataset/smoke_fire/README.txt`, `models/SMOKE_FIRE_MODEL.txt` |
| Smoking | `models/smoking_detection.pt` | `IVAP_SERVICE/dataset/smoking/README.txt`, `models/SMOKING_MODEL.txt` |
| Fall | `models/fall_detection.pt` | `IVAP_SERVICE/dataset/fall/README.txt`, `models/FALL_MODEL.txt` |
