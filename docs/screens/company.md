# ข้อมูลบริษัท — `company`

**อัปเดต:** 2026-06-16  
**Route:** `/app/company` (redirect จาก `/app/settings/company`) · **Priority:** **P1**  
**Product Hub:** ยังไม่มี id ใน SCREENS (audit §I.3 แนะนำ `company`)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `company` |
| **Role** | `tenant` |
| **Component หลัก** | `company-general.component.ts` |
| **Panel** | `company-profile-panel.component.ts` |
| **Guard** | `UnsavedChangesGuard` on deactivate |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

โปรไฟล์ tenant — ชื่อ, โลโก้, ข้อมูลติดต่อ, locale, timezone

**PPE go-live:** ตั้งชื่อบริษัท + logo สำหรับ white-label chrome

---

## 3. โครงสร้าง UI

```
CompanyGeneralComponent
└── CompanyProfilePanelComponent (ivap-panel form)
    fields: name*, description, legal_name, contact_email, contact_phone
    locale (th/en), default_timezone
    logo upload + preview
    save / discard (ถ้า canEdit)
read-only ถ้าไม่มี settings:write
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Save | ปุ่ม | `TenantCompanyProfileService.update` |
| Logo | file input | upload + preview URL |
| Navigate away dirty | router | UnsavedChangesGuard confirm |
| Discard | ปุ่ม | reset form |

---

## 5. User flows

1. Sidebar Company / Settings company
2. แก้ชื่อ + locale TH
3. อัปโหลด logo → save
4. App shell แสดง logo ใหม่ (cache bust)

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| name | required |
| locale | required th\|en |
| default_timezone | required |

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Load profile | GET tenant company | `TenantCompanyProfileService.load` |
| Update | PATCH | `TenantCompanyProfileService.update` |
| Logo upload | multipart | profile service |

---

## 8. Guards / Redirects

`/app/settings/company` → `/app/company`  
`canDeactivate` → unsaved changes dialog

---

## 9. Feature flags

RBAC `settings:read` / `settings:write`

---

## 10. i18n

Prefix `SETTINGS.COMPANY_*`, `NAV.COMPANY`

---

## 11. Responsive

Form single column; logo preview stack mobile

---

## 12. Screenshots

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `company.png` | ~1184×814 (#main-content) | มีใน SCREENS + capture batch |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Save profile | ☐ | |
| Logo upload | ☐ | |
| Unsaved guard | ☑ | |
| Read-only without write | ☑ | RBAC |

---

## 14. Known gaps / backlog

- ยังไม่มี Product Hub SCREENS entry + snapshot
- Settings rail มี company redirect — ไม่ใช่ child route แยกใน settings shell
