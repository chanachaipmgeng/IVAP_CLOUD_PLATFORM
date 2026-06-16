# รายละเอียดหน้าจอ IVAP (Screen Specs)

เอกสารชุดนี้เป็น **แหล่งความจริงรายละเอียด** ต่อหน้า — component map, flows, API, mobile, audit notes

| ชั้น | ที่อยู่ | เก็บอะไร |
|------|---------|----------|
| **Screen specs (ที่นี่)** | `docs/screens/*.md` | รายละเอียดเต็ม |
| **Product Hub** | [`ivap-product-overview.html`](../product-hub/ivap-product-overview.html) | สรุป `purpose` / `usage[]` + snapshot |
| **Audit รวม** | [`audit-หน้าจอทั้งระบบ.md`](../audit-หน้าจอทั้งระบบ.md) | index + checklist walkthrough |

---

## วิธีเพิ่มหน้าจอใหม่

1. Copy [`_TEMPLATE.md`](./_TEMPLATE.md) → `{id}.md`
2. อ่าน component + routes + i18n จากโค้ดจริง
3. Walkthrough บน `:4200` + API `:8000` (desktop + mobile)
4. แคป snapshot → `docs/product-hub/screenshots/{id}.png`
5. สรุป 2–3 บรรทัดลง `SCREENS` ใน Product Hub (อย่า copy เนื้อหายาวซ้ำ)
6. อัปเดตตารางด้านล่าง + audit checklist ถ้าเกี่ยวข้อง

---

## มาตรฐาน Screenshot

| ประเภทหน้า | วิธีแคป | ไฟล์ |
|------------|---------|------|
| **App shell** (tenant/superadmin) | Viewport 1440×900, ไม่ full-page | `{id}.png` |
| **Landing** | Full-page scroll (hero → footer) | `landing.png` |
| **Auth** (login/register) | Viewport 1440×900; mobile 390×844 แยกไฟล์ optional | `login.png`, `login-mobile.png` |
| **ธีม** | Dark เป็นค่าเริ่มต้น IVAP | — |

```powershell
# จาก repo root
.\scripts\capture-product-hub-screenshots.ps1
```

Public routes (landing/login) แคป **ก่อน** batch tenant — ไม่ต้อง login

---

## ดัชนีหน้าจอ

### Public / Auth (เฟส 1)

| id | Route | เอกสาร | Priority | สถานะ spec |
|----|-------|--------|----------|------------|
| `landing` | `/` | [landing.md](./landing.md) | P2 | ✅ |
| `login` | `/login` | [login.md](./login.md) | **P0** | ✅ |
| `register` | `/register` | — | P2 | ☐ รอ |
| `forgot-password` | `/forgot-password` | — | P1 | ☐ รอ |
| `sso-complete` | `/auth/sso-complete` | — | P2 | ☐ รอ |

### Tenant (Product Hub — รอ spec ละเอียด)

ดูรายการครบใน [`SCREENS`](../product-hub/ivap-product-overview.html) — ลำดับ rollout แนะนำ: PPE P0 (locations → cameras → pipelines → live → events → settings-notifications) ตาม [`audit-หน้าจอทั้งระบบ.md`](../audit-หน้าจอทั้งระบบ.md) §I.1

### Superadmin + Error

| กลุ่ม | หมายเหตุ |
|-------|----------|
| Superadmin 6 หน้าใน Hub | หลัง tenant P0 |
| `/error/403`, `/error/500`, `404` | ท้าย rollout |

---

## ลำดับ rollout (หลังเฟส 1)

| ลำดับ | กลุ่ม | หน้าถัดไป |
|-------|-------|-----------|
| 2 | Auth | register, forgot-password, sso-complete |
| 3 | PPE P0 | locations, cameras, pipelines, live, events, settings-notifications |
| 4 | Tenant ops | dashboard, analytics, face-monitor |
| 5 | Config + AI Studio + Settings | ตาม SCREENS |
| 6 | Superadmin + Error | platform + error pages |

---

## ลิงก์ที่เกี่ยวข้อง

- [Product Hub README](../product-hub/README.md)
- [UI audit findings](../ui-audit-findings-th.md)
- [อ้างอิง Frontend routes](../อ้างอิง-หน้า-Frontend-และโครงสร้าง.md)
- [frontend-ui-chrome.md](../frontend-ui-chrome.md)
