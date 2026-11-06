# Superadmin — Docs Hub — `superadmin-docs`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-docs`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-docs.png`  
**Route:** `/superadmin/docs/*` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-docs` |
| **Role** | `superadmin` |
| **Layout shell** | `SuperadminLayoutComponent` → `DocsLayoutComponent` |
| **Components** | `docs-layout.component.ts`, `docs-viewer.component.ts` |
| **Routes file** | `features/superadmin/docs/docs.routes.ts` |
| **Guard** | `authGuard` + `superadminGuard` |

**Child routes (default → `product-overview`):**

| segment | docPath |
|---------|---------|
| `product-overview` | `/docs/product-hub/ivap-product-overview.html` (iframe) |
| `plan-kanban` | `/docs/plan-hub/ivap-plan-kanban.html` |
| `architecture` | `/docs/สถาปัตยกรรมระบบ.md` |
| `database-models` | `/docs/ฐานข้อมูลและโมเดลข้อมูล.md` |
| `data-integration` | `/docs/data-integration-blueprint.md` |
| `frontend-ui-chrome` | `/docs/frontend-ui-chrome.md` |
| `frontend-structure` | `/docs/อ้างอิง-หน้า-Frontend-และโครงสร้าง.md` |
| `pipeline-ux` | `/docs/ไปป์ไลน์-UX-และ-ROI.md` |
| `api-websocket` | `/docs/อ้างอิง-API-และ-WebSocket.md` |
| `api-versioning` | `/docs/api-versioning.md` |
| `env-redis-worker` | `/docs/ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md` |
| `training-guidelines` | `/docs/แนวทางเทรนโมเดล-SaaS-PPE.md` |
| `face-recognition` | `/docs/คู่มือ-Face-Recognition.md` |
| `admin-manual` | `/docs/คู่มือผู้ดูแลระบบ.md` |
| `security-operations` | `/docs/ความปลอดภัยและการปฏิบัติการ.md` |
| `troubleshooting` | `/docs/การแก้ปัญหาเบื้องต้น.md` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ศูนย์เอกสาร in-app สำหรับทีม platform — อ่าน Product Hub, architecture, runbook โดยไม่เปิด repo

---

## 3. โครงสร้าง UI

```
DocsLayoutComponent
├── left nav (220px, cyber dark theme — ไม่ใช่ ivap-app-shell M3)
│   brand "IVAP Docs Hub"
│   nav groups ×6 (Overview, Architecture, Frontend, Backend, AI, Ops)
│   routerLink แต่ละ doc
└── router-outlet → DocsViewerComponent
      ├── .html → iframe full height
      └── .md → ngx-markdown prose-invert scroll
```

| Section | หมายเหตุ |
|---------|----------|
| Loading | mat-spinner overlay |
| Error | `DOCS_HUB.LOAD_ERROR` + broken_image icon |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Nav link | click | navigate + load doc |
| iframe/markdown | load | spinner off |
| load fail | error | error state |

---

## 5. User flows

1. Superadmin sidebar → Docs → `/superadmin/docs/product-overview`
2. สลับ rail → Architecture → อ่าน markdown
3. เปิด Plan Kanban ใน iframe (localStorage kanban ทำงานใน iframe)

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| `/docs/*` 404 (prod ไม่ copy docs) | error panel |
| Mobile ≤900px | nav ด้านบน, content ด้านล่าง |

---

## 6. ฟอร์ม / Validation

*(ไม่มี)*

---

## 7. API / Services

Static assets จาก dev server / nginx — **ไม่เรียก REST API**

| ประเภท | แหล่ง |
|--------|-------|
| HTML hubs | `/docs/product-hub/...`, `/docs/plan-hub/...` |
| Markdown | `/docs/*.md` via `ngx-markdown` `[src]` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| `/superadmin/docs` | redirect → `product-overview` |
| ไม่ superadmin | block |

---

## 9. Feature flags

*(ไม่มี)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `DOCS_HUB.*` | `SUBTITLE`, `GROUP_OVERVIEW`, `PRODUCT_OVERVIEW`, `LOAD_ERROR` |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| ≤900px | single column; side nav ไม่ sticky full height |
| Desktop | 2-col grid nav + content |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-docs.png` | ~1184×814 (#main-content) | product-overview iframe |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | nav labels |
| ใช้งานได้ end-to-end | ☐ | ต้อง serve `/docs` static |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- UI แยกจาก M3 tenant shell (cyber theme ใน docs-layout)
- ยังไม่มี Hub id / snapshot script entry
- Thai MD filenames ต้อง encode ถูกบน static server
