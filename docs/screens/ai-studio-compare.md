# AI Studio — Compare — `ai-studio-compare`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`ai-studio-compare`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-studio-compare.png`  
**Route:** `/app/ai-studio/compare` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-compare` |
| **Role** | `tenant` |
| **Guard** | `aiStudioFeatureGuard` |
| **Layout shell** | `AiStudioLayoutComponent` + `AiStudioNavComponent` |
| **Component หลัก** | `compare/model-compare.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

เทียบโมเดล YOLO สองตัวจากผลประเมินล่าสุดที่ `status=completed` — mAP, precision, recall, class list และ AP50 ต่อคลาส

---

## 3. โครงสร้าง UI

```
AiStudioSectionHeader
select left model / right model
select dataset + snapshot
Compare, Evaluate left, Evaluate right
metric cards per side
per-class AP50 table
```

---

## 4. การโต้ตอบ

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Compare | ปุ่ม | `GET /ai-studio/models/compare` |
| Evaluate | ปุ่ม | `POST /ai-models/{id}/evaluate` แล้ว poll จนเสร็จ จากนั้นเทียบใหม่ |
| Dataset snapshot | เลือก | ส่ง `dataset_version_id` ตอนประเมิน |

ถ้าโมเดลยังไม่มี evaluation ที่เสร็จ ฝั่งนั้นแสดงว่ายังไม่มีผล ไม่สร้างตัวเลขเอง

---

## 5. User flows

1. AI Models → Compare models หรือเมนู AI Studio → Compare
2. เลือกโมเดลสองตัว
3. ถ้ายังไม่มีผล ให้เลือกชุดข้อมูลแล้วสั่งประเมิน
4. อ่านตารางต่อคลาส

---

## 6. ฟอร์ม / Validation

ต้องเลือกโมเดลคนละตัว ชุดข้อมูลจำเป็นเฉพาะตอนสั่งประเมิน

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Compare | `AIStudioService.compareModels` → `GET /ai-studio/models/compare` (`ai_studio:read`) |
| Evaluate / list evaluations | `AIModelService` → `POST /ai-models/{id}/evaluate` (`models:write`) และ `GET /ai-models/{id}/evaluations` (`models:read`) |
| Dataset snapshots | `AIStudioService.listDatasetVersions` |

---

## 8. Guards / Redirects

`aiStudioFeatureGuard`

---

## 9. Feature flags

`ENABLE_AI_STUDIO`

---

## 10. i18n

Prefix `MODEL_COMPARE.*`, `NAV.AI_STUDIO_COMPARE`

---

## 11. Responsive

ตารางต่อคลาสเลื่อนแนวนอนและมีหัวตารางติดด้านบน

---

## 12. Screenshots

แคปหลังหน้าเปิดได้ที่ `/app/ai-studio/compare`

---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Compare latest completed | ☑ | หน้าเทียบ Phase1 Box Detector GPU กับ Phase1 Compare Baseline |
| Unevaluated side shows empty | ☑ | API คืน `evaluation: null` เมื่อยังไม่มีผล |

---

## 14. Known gaps / backlog

- ประเมินต้องมี inference worker และไฟล์น้ำหนักบนดิสก์
- หน้านี้เทียบสองโมเดลของ tenant จากผลประเมินใน Postgres
- การเทียบเวอร์ชันของ `model_key` เดียวกันอยู่ที่หน้าโมเดลบริษัท ปุ่ม «เทียบเวอร์ชัน» เรียก `POST /ai-models/{id}/versions/compare` เมื่อ registry cutover เปิด ถ้า core ปิดหรือยังไม่มีสองเวอร์ชัน หน้านี้ยังใช้ได้ตามเดิม
