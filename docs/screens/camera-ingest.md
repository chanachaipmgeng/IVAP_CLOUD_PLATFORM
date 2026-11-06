# Browser camera ingest — `camera-ingest`

**อัปเดต:** 2026-06-16  
**Route:** `/app/cameras/ingest/:feedId` · **Priority:** **P2**  
**Product Hub:** ยังไม่มี id ใน SCREENS (audit §I.3 แนะนำ `camera-ingest`)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `camera-ingest` |
| **Role** | `tenant` (minimal shell — ไม่มี sidebar) |
| **Layout shell** | standalone page (นอก `CamerasLayoutComponent`) |
| **Component หลัก** | `browser-camera-ingest.component.ts` |
| **Child** | `InlineBrowserWebcamPushComponent` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ส่งภาพจาก webcam ไป worker ผ่าน Redis — คู่กับ pipeline `camera_protocol: browser`

**PPE manual test:** เปิด URL นี้ (หรือ ingest ฝังใน live-stream) ถึงจะมี frame

---

## 3. โครงสร้าง UI

```
back link → /app/cameras
title + hint
app-inline-browser-webcam-push (feedId, autoStart, compact=false)
```

Query: `?autostart=1` หรือ `true`

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Webcam push | start/stop | ส่ง frame ไป `browser://{feedId}` |
| Back | link | cameras hub |

---

## 5. User flows

1. สร้างกล้อง protocol browser + pipeline
2. เปิด `/app/cameras/ingest/{feedId}?autostart=1`
3. อนุญาต camera → worker รับ frame
4. ดูผลที่ live-stream / pipelines

---

## 6. ฟอร์ม / Validation

ไม่มี — feedId จาก route param

---

## 7. API / Services

Client-side webcam → Redis ingest (ผ่าน `InlineBrowserWebcamPushComponent`) — ไม่เรียก REST โดยตรง

---

## 8. Guards / Redirects

Tenant auth; route แยกจาก cameras layout (`ingest/:feedId` ก่อน layout child)

---

## 9. Feature flags

ต้องมี browser camera + pipeline running

---

## 10. i18n

Prefix `BROWSER_INGEST.*`

---

## 11. Responsive

max-width lg centered — เหมาะมือถือ/tablet ทดสอบ site

---

## 12. Screenshots


Optional — transient UI; ใช้ placeholder หรือแคปด้วยมือ

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| feedId จาก URL | ☑ | |
| autostart query | ☑ | |
| PPE browser flow | ☐ | manual |

---

## 14. Known gaps / backlog

- ยังไม่มี Product Hub entry + snapshot
- Ingest ฝังใน live-stream / wall / face-monitor เป็นหลัก — หน้านี้เป็น deep-link แยก
