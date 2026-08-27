# Settings — Enterprise — `settings-enterprise`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`settings-enterprise`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/settings-enterprise.png`  
**Route:** `/app/settings/enterprise` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-enterprise` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Wrapper** | `settings-enterprise.component.ts` |
| **Panel** | `enterprise-admin-panel.component.ts` |
| **Guard** | `settingsPermissionGuard('settings:write')` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

Enterprise admin — custom RBAC roles, SSO providers, tenant quotas/limits (ตามที่เปิด)

**PPE starter:** ส่วนใหญ่ไม่ใช้ — สำหรับ tenant enterprise เต็มรูปแบบ

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (ENTERPRISE.SETTINGS_TAB)
EnterpriseAdminPanelComponent sections:
├── RBAC: my roles/permissions summary
│   tenant roles table (code, name, permissions, system/custom)
│   add/edit role → RbacRoleDialogComponent (lazy)
├── SSO providers table + form (OIDC/SAML fields)
├── Quotas / usage (ถ้ามีข้อมูล)
└── related export jobs snippet (optional)
```

---

## 4. การโต้ตอย (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Add role | ปุ่ม | RBAC role dialog |
| Edit custom role | row | dialog permissions[] |
| Delete role | confirm | ไม่ลบ system roles |
| SSO save | form submit | upsert provider |
| SSO test | ปุ่ม | validation (ถ้ามี) |

User assignment อยู่ที่ [users.md](./users.md) dialog

---

## 5. User flows

1. Company admin → Settings → Enterprise
2. สร้าง custom role «PPE Supervisor» + permissions
3. ไป Users → assign role
4. (Optional) ตั้ง SSO OIDC

---

## 6. ฟอร์ม / Validation

SSO form: issuer, client_id, endpoints — Validators ตาม provider type  
Role dialog: code unique, permissions array

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| RBAC me / tenant roles | `EnterpriseService` |
| SSO CRUD | enterprise SSO APIs |
| Role dialog save | PUT/POST rbac roles |

---

## 8. Guards / Redirects

`settings:write` required — else `/app/settings`

---

## 9. Feature flags

Enterprise features ตาม tenant plan + backend flags

---

## 10. i18n

Prefix `ENTERPRISE.*`

---

## 11. Responsive

Tables horizontal scroll; forms stack

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-enterprise.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| RBAC role CRUD | ☐ | |
| My permissions display | ☑ | |
| SSO section | ☐ | enterprise only |
| Guard | ☑ | |

---

## 14. Known gaps / backlog

- JWT `permissions[]` migration phases 6–10 — ดู `docs/enterprise-schema-migration.md`
- Quotas UI อาจว่างถ้า backend ไม่ส่ง
