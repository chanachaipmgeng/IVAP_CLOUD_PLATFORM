# โมเดล AI — `ai-models`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`ai-models`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-models.png`  
**Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-models` |
| **Route** | `/app/ai-models` |
| **Role** | `tenant` |
| **Guard** | `companyAdminGuard` |
| **Component หลัก** | `company-ai-models.component.ts` |
| **Dialog** | `AIModelDialogComponent` (mode `tenant`) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

น้ำหนัก .pt ระดับบริษัท — อัปโหลด, version history, rollback, เลือกตอนสร้าง pipeline

**PPE:** bootstrap `th_ppe_core` weights — ตรวจ active + map50 ก่อน preset

**RBAC:** `models:read` / `models:write`

---

## 3. โครงสร้าง UI

```
page-header + upload (dialog)
filters: search, status (all/active/inactive), type (yolo/face/custom)
app-view-toggle cards | table
app-kpi-grid: total, active, with metrics, in pipelines
cards/table rows: name, type, map50, pipelines count, version, class list, status badge
actions: edit dialog, test in playground, compare models, compare versions
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Upload / Edit | dialog | upload ไม่ทับเดิม; version history; rollback |
| Test playground | ปุ่ม | `/app/ai-studio/playground?model_id&model_path&algorithm` |
| Compare models | ปุ่มหัวหน้า | `/app/ai-studio/compare` |
| Compare versions | ปุ่มบนการ์ดหรือตาราง | `POST /ai-models/{id}/versions/compare` แสดงคะแนนผู้สมัครกับเวอร์ชันที่ใช้งานจาก core เมื่อมีสองเวอร์ชัน |
| Filters | change | client-side `filteredModels` |
| View toggle | cards/table | local |

Superadmin: `?company_id=` จาก Companies dialog

---

## 5. User flows

### PPE

1. ตรวจ model PPE active หลัง bootstrap
2. อัปโหลด fine-tune ใหม่ → version ใหม่
3. สร้าง pipeline เลือก model จาก dialog ขั้น 1

---

## 6. ฟอร์ม / Validation

Upload dialog — file .pt, metadata; ไม่ overwrite version เดิม

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List | GET company AI models | `AIModelService.listForCompany` |
| Upload/version | via dialog | `AIModelService` |

---

## 8. Guards / Redirects

`companyAdminGuard` — user ธรรมดาอาจไม่เข้าได้

---

## 9. Feature flags

Playground test ตาม `canTestModelInPlayground(model)`

---

## 10. i18n

Prefix `COMPANY_AI_MODELS.*`, `NAV.AI_MODELS`

---

## 11. Responsive

Cards grid responsive; table scroll mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-models.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| List + KPI | ☑ | |
| Upload dialog | ☐ | |
| Rollback | ☐ | |
| Playground link | ☑ | |
| companyAdminGuard | ☑ | |

---

## 14. Known gaps / backlog

- Global platform models อยู่ superadmin — คนละหน้า
- PPE bootstrap script แยก: `scripts/bootstrap-ppe-models.ps1`
