# Algorithm Store — `algorithms`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`algorithms`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/algorithms.png`  
**Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `algorithms` |
| **Route** | `/app/algorithms` |
| **Role** | `tenant` |
| **Component หลัก** | `algorithm-store.component.ts` |
| **Dialog** | `algorithm-detail-dialog.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

คลังพฤติกรรม AI (~119 algorithms) — ค้นหา, ดู schema, นำ `algorithm_code` ไปสร้าง pipeline

**PPE:** หา PPE / safety category → Apply to pipeline → `?prefill_algorithm=`

---

## 3. โครงสร้าง UI

```
page-header + link → ai-models
search field (ivapField toolbar)
category chips (toggle filter)
algorithm cards grid:
  name, category, ready model count badge
  custom_logic: badge worker รันได้ / ยังรันไม่ได้ ตาม `runtime_ready`
  actions: detail dialog, apply to pipeline (ปิดเมื่อ custom_logic ยังรันไม่ได้)
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Category chip | toggle | reload list |
| Search | enter/blur | `loadAlgorithms` |
| Detail | ปุ่ม | `AlgorithmDetailDialogComponent` — config schema |
| Apply | ปุ่ม | `/app/pipelines?prefill_algorithm={code}` — ปิดเมื่อ `model_type=custom_logic` และ `runtime_ready=false` |
| Runtime badge | การ์ด `custom_logic` | `worker รันได้` เมื่อมีปลั๊กอินใน worker; `ยังรันไม่ได้` เมื่อยังไม่มีปลั๊กอิน |
| AI models link | routerLink | `/app/ai-models` (+ company_id) |

---

## 5. User flows

1. Algorithms → filter Safety & PPE
2. เปิด detail ดู config schema
3. Apply → pipelines wizard ขั้น 1 prefill algorithm
4. ตรวจ badge «N models ready» จาก tenant weights

---

## 6. ฟอร์ม / Validation

Search input only

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Categories | GET `/algorithms/categories` | `AlgorithmService.getCategories` |
| List | GET `/algorithms` | `AlgorithmService.list` — แต่ละแถวมี `runtime_ready` (`custom_logic` เป็นจริงเฉพาะรหัสที่มีปลั๊กอิน เช่น `people_counting`, `smoking_identity`, `line_crossing`) |
| Tenant models | GET company models | `AIModelService.listForCompany` (ready count) |

Superadmin: `?company_id=` สำหรับ model scope

---

## 8. Guards / Redirects

Tenant guards

---

## 9. Feature flags

ไม่ซ่อน — ready count ว่างถ้าไม่มี model match

---

## 10. i18n

Prefix `ALGORITHMS.*` — category labels บางส่วน EN ใน `CATEGORY_LABELS` constant

---

## 11. Responsive

Chip wrap; card grid 1→2→3 cols

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `algorithms.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Search + category | ☑ | |
| Detail dialog | ☑ | |
| Apply → pipelines | ☑ | deep-link; ปิดเมื่อกฎยังรันไม่ได้ |
| Runtime badge | ☑ | `runtime_ready` บนการ์ด `custom_logic` |
| Ready model badge | ☐ | ต้องมี weights |

---

## 14. Known gaps / backlog

- Category display names hardcoded EN ใน component
- ไม่สร้าง pipeline ในหน้านี้ — redirect เท่านั้น
