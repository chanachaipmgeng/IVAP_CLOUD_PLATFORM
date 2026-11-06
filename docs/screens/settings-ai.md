# Settings — AI Thresholds — `settings-ai`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`settings-ai`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/settings-ai.png`  
**Route:** `/app/settings/ai` · **Priority:** P1

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-ai` |
| **Layout shell** | `SettingsLayoutComponent` + `app-settings-nav` |
| **Component** | `settings-ai.component.ts` |
| **State** | `SettingsPageService.aiConfigForm` |
| **Guard** | tenant auth (ไม่ต้อง `settings:write` — เปิดให้ admin ทั่วไป) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ตั้งค่า default AI inference ต่อ tenant — confidence, NMS, face recognition threshold

**PPE:** ปรับ confidence/NMS หลังทดสอบ false positive บนสนามจริง

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (AI_THRESHOLDS + FACE_THRESHOLD_HINT)
ivap-panel form:
  info hint row
  confidence_threshold (0–1, step 0.05)
  nms_threshold
  face_threshold
  Save → page.saveAIConfig()
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Number inputs | edit | mark form dirty |
| Save | submit | PUT ai-config |
| Navigate away | router | `UnsavedChangesGuard` (settings layout) |

---

## 5. User flows

1. Settings → AI thresholds
2. ลด confidence 0.5 → 0.45
3. Save → toast `TOAST.SETTINGS_AI_SAVED`
4. Pipeline ใหม่ inherit default (ตาม backend merge)

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| `confidence_threshold` | min 0 max 1 step 0.05 |
| `nms_threshold` | min 0 max 1 step 0.05 |
| `face_threshold` | min 0 max 1 step 0.05 |

Load จาก `GET /settings` → `ai_default_config`

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| Load | GET | `/api/v1/settings` | `SettingService.get` |
| Save | PUT | `/api/v1/settings/ai-config` | `SettingService.updateAIConfig` |

Body: `{ ai_default_config: { confidence_threshold, nms_threshold, face_threshold } }`

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| `/app/settings` | redirect → `notifications` |
| dirty form | confirm ก่อนออก |

---

## 9. Feature flags

*(ไม่มี gate เฉพาะหน้า)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `SETTINGS.*` | `AI_THRESHOLDS`, `CONFIDENCE_THRESHOLD`, `NMS_THRESHOLD`, `FACE_THRESHOLD`, `SAVE_AI_CONFIG` |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Mobile | full-width fields; save ปุ่ม self-start |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-ai.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ยังไม่มี Product Hub id (audit §I.3)
- ไม่ override per-pipeline ที่นี่ — ใช้ pipelines editor
