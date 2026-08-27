# Live Stream (Pipeline) — `live-stream`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`live-stream`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/live-stream.png`  
**Route:** `/app/live/:pipelineId` · **PPE P0:** ขั้นที่ 4

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `live-stream` |
| **Role** | `tenant` |
| **Priority** | **P0** |
| **Layout shell** | `LiveLayoutComponent` — **ซ่อน** section rail header; sidebar ไฮไลต์ **Pipelines** |
| **Component หลัก** | `live-stream.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดูสตรีมสดของ pipeline เดียว พร้อม **bbox overlay AI** แบบเรียลไทม์ — ยืนยันว่า PPE inference ทำงานก่อน go-live

**PPE manual:** กล้อง `browser` ต้องเปิดหน้านี้ + ingest strip ถึงจะส่งเฟรม

---

## 3. โครงสร้าง UI

```
toolbar: กลับ pipelines, ชื่อ pipeline, REC indicator, stream mode toggle
app-media-player (WS canvas | WebRTC WHEP)
├── bbox overlay (เมื่อ client_bbox_overlay + mode WS)
├── frame timestamp / FPS
app-inline-browser-webcam-push (browser protocol เท่านั้น)
sibling pipeline banner (ถ้ามี)
status: รอสัญญาณ / error
```

| องค์ประกอบ | รายละเอียด |
|------------|------------|
| Player | `MediaPlayerComponent` |
| WS | JPEG frames + metadata บน canvas |
| WebRTC | เมื่อ `ENABLE_MEDIAMTX_PUBLISH` — default อาจ promote |
| Bbox | `pipelineBboxOverlayEnabled()` + `systemFeatures.clientBboxOverlay()` |
| Fullscreen | toggle บน container |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| กลับ | ลิงก์ | `/app/pipelines` |
| Stream mode | WS ↔ WebRTC | ถ้า `canUseWebRtcView` |
| Fullscreen | ปุ่ม | fullscreen API |
| Browser ingest | strip ด้านล่าง | ส่งภาพเข้า pipeline |
| Event toast | WS `/events` | snackbar เหตุการณ์ใหม่ (filtered pipeline) |

---

## 5. User flows

### PPE happy path

1. Pipeline **running** → จาก list กด Live
2. รอภาพ ≤5s — ไม่ค้าง «รอสัญญาณ» นาน
3. ตรวจ bbox บนคน/หมวก (label ตามโมเดล v1 อาจเป็น `head` — ดู [events.md](./events.md))
4. ทิ้งเปิด ~5 นาที — ไม่ leak memory / ไม่ disconnect เงียบ

### Browser camera

1. สร้างกล้อง protocol `browser`
2. เปิด live stream ของ pipeline นั้น
3. อนุญาต webcam → ingest strip ส่งเฟรม

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| Pipeline stopped | error / รอสัญญาณ |
| Invalid pipelineId | `pipelineLoadError` |
| WebRTC ไม่รองรับ browser | บังคับ WS |
| Legacy pipeline ไม่มี bbox flag | restart หนึ่งครั้ง |

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม

---

## 7. API / Services

| การกระทำ | Endpoint / ช่องทาง | Service |
|----------|-------------------|---------|
| Load pipeline | GET `/pipelines/{id}` | `PipelineService` |
| WS stream | `ws://.../stream/{id}?token=` | `WebSocketService` |
| WS events | `/events?token=` | filter ตาม pipelineId |
| WHEP | `buildPipelineWhepUrl` | WebRTC |
| Features | GET `/system/features` | `SystemFeaturesService` |

---

## 8. Guards / Redirects

Param `:pipelineId` จาก `live.routes.ts`  
Nav: `isLivePipelineStreamUrl` → sidebar active Pipelines

---

## 9. Feature flags

| Flag | ผล |
|------|-----|
| `client_bbox_overlay` | แสดง bbox บน canvas WS |
| `ENABLE_MEDIAMTX_PUBLISH` | เปิด WebRTC path |

---

## 10. i18n

`LIVE.*`, `LIVE_STREAM.*`, status warning labels

---

## 11. Responsive

Video container responsive; ingest strip stack บนมือถือ; toolbar wrap

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `live-stream.png` | ~1184×814 (#main-content) | capture ใช้ pipeline running จาก seed (dynamic ใน `capture.mjs`) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ภาพไม่ค้าง >5s | ☑ | audit §B7 |
| Bbox sync metadata | ☑ | ต้อง overlay ON |
| Browser ingest ทำงาน | ☐ | ถ้าใช้ browser cam |
| FPS ใกล้ target_fps | ☐ | วัด manual |
| ป้ายรอสัญญาณ readable | ☑ | ui-audit r3 |

---

## 14. Known gaps / backlog

- WebRTC vs WS default ขึ้นกับ feature load timing
- EventDetail จาก live — ผ่าน `EventDetailLauncherService` แยก
