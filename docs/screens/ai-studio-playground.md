# AI Studio — Playground — `ai-studio-playground`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`ai-studio-playground`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-studio-playground.png`  
**Route:** `/app/ai-studio/playground` (default `/app/ai-studio`) · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-playground` |
| **Role** | `tenant` |
| **Guard** | `aiStudioFeatureGuard` (`ENABLE_AI_STUDIO=false` → block) |
| **Layout shell** | `AiStudioLayoutComponent` + `AiStudioNavComponent` |
| **Component หลัก** | `playground/playground.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ทดสอบ inference แบบ ad-hoc — อัปโหลดภาพ/วิดีโอ/webcam, เลือก YOLO หรือ InsightFace, ดู detection + bbox overlay

**PPE:** ทีม ops ทดสอบ weight ก่อน deploy pipeline; deep-link จาก [ai-models.md](./ai-models.md) (`?model_id`, `model_path`, `algorithm`)

---

## 3. โครงสร้าง UI

```
AiStudioSectionHeader
KPI: worker online, history count, last latency
input tabs: image | video | webcam
algorithm select (yolov8 / insightface)
model path select (tenant active models filtered)
selected model class list
confidence slider
Run → progress bar
result: annotated image / compare toggle
detection list + filter
history sidebar
actions: save to dataset dialog
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| File drop / pick | image/video | preview + metadata |
| Webcam | capture | JPEG → run |
| Run inference | ปุ่ม | queue job → poll status |
| Model select | change | filter by algorithm type |
| Save to dataset | dialog | `SaveToDatasetDialogComponent` |
| History item | คลิก | reload past result |

Query params: `company_id`, `model_id`, `model_path`, `algorithm`

---

## 5. User flows

1. AI Studio → Playground (default)
2. เลือก model PPE จาก ai-models link
3. อัปโหลดภาพ site → Run
4. ตรวจ detections → Save to dataset (optional)

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| Worker offline | KPI แดง; run fail |
| ไม่มี active model | fallback default yolov8n / buffalo_l |
| Video tab | ส่ง clip ไป worker queue |

---

## 6. ฟอร์ม / Validation

ต้องมีไฟล์หรือ webcam capture ก่อน run; confidence 0–1

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Run / status / history | `AIStudioService` |
| Model list | `AIModelService` |
| Playground volume | worker queue + `/playground` storage |

Poll status interval while job running

---

## 8. Guards / Redirects

`aiStudioFeatureGuard` — PPE starter อาจซ่อน AI Studio จาก sidebar

---

## 9. Feature flags

`ENABLE_AI_STUDIO` env; plan tier อาจซ่อน hub

---

## 10. i18n

Prefix `AI_STUDIO.PLAYGROUND_*`, `AI_STUDIO.*`

---

## 11. Responsive

Two-column result stack mobile; webcam tab ต้อง HTTPS

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-playground.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Image run + bbox | ☐ | ต้อง GPU worker |
| Model deep-link | ☑ | จาก ai-models |
| Save to dataset | ☐ | |
| Worker status KPI | ☑ | |

---

## 14. Known gaps / backlog

- ต้องมี inference worker online
- Video inference ช้ากว่า image — ไม่ block UI ด้วย poll
