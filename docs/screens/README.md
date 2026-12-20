# รายละเอียดหน้าจอ IVAP (Screen Specs)

เอกสารชุดนี้เป็น **แหล่งความจริงรายละเอียด** ต่อหน้า — component map, flows, API, mobile, audit notes

| ชั้น | ที่อยู่ | เก็บอะไร |
|------|---------|----------|
| **Screen Guide (คู่มือใช้งาน)** | [`screen-guide/ivap-screen-guide.html`](../screen-guide/ivap-screen-guide.html) | หน้าหลัก/ลูก + แคป + purpose/usage · กรอง role |
| **Screen specs (ที่นี่)** | `docs/screens/*.md` | รายละเอียดเต็ม |
| **Product Hub** | [`ivap-product-overview.html`](../product-hub/ivap-product-overview.html) | สรุป `purpose` / `usage[]` + snapshot (~50 หน้าใน `SCREENS`) |
| **งานค้าง go-live** | [`สถานะงานที่เหลือ.md`](../สถานะงานที่เหลือ.md) | P0/P1/P2 ops · โมเดล · เอกสารลูกค้า |

---

## วิธีเพิ่มหน้าจอใหม่

1. Copy [`_TEMPLATE.md`](./_TEMPLATE.md) → `{id}.md`
2. อ่าน component + routes + i18n จากโค้ดจริง
3. Walkthrough บน `:4200` + API `:8000` (desktop + mobile)
4. แคป snapshot → `docs/product-hub/screenshots/{id}.png`
5. สรุป 2–3 บรรทัดลง `SCREENS` ใน Product Hub (อย่า copy เนื้อหายาวซ้ำ)
6. อัปเดตตารางด้านล่าง
7. ตรวจ layout spacing (H11–H14): `node frontend/scripts/layout-audit.mjs` · ดู [`frontend-ui-chrome.md`](../frontend-ui-chrome.md) § Layout utilities

---

## มาตรฐาน Screenshot

| ประเภทหน้า | วิธีแคป | ไฟล์ | ขนาดโดยประมาณ |
|------------|---------|------|----------------|
| **App shell** (tenant/superadmin) | `#main-content` เท่านั้น (ไม่มี sidebar/header) | `{id}.png` | ~1184×814 ใน viewport 1440×900 |
| **Landing** | Full-page scroll (hero → footer) | `landing.png` | 1440×… |
| **Auth** (login/register/forgot) | Viewport 1440×900 | `login.png`, … | 1440×900 |
| **SSO complete** | Transient — แคปด้วยมือหรือ placeholder | `sso-complete.png` (optional) | — |
| **ธีม** | สคริปต์ค่าเริ่มต้น **dark** · ชุดใน repo ปัจจุบัน **light** (`-Light`) | — | — |

```powershell
# จาก repo root — content only + dark (ค่าเริ่มต้นสคริปต์)
.\scripts\capture-product-hub-screenshots.ps1

# ธีมสว่าง
.\scripts\capture-product-hub-screenshots.ps1 -Light

# รวม sidebar + header
.\scripts\capture-product-hub-screenshots.ps1 -FullChrome
```

Public routes แคป **ก่อน** batch tenant — ไม่ต้อง login

---

## ดัชนีหน้าจอ

### Public / Auth ✅

| id | Route | เอกสาร | Priority |
|----|-------|--------|----------|
| `landing` | `/` | [landing.md](./landing.md) | P2 |
| `login` | `/login` | [login.md](./login.md) | **P0** |
| `register` | `/register` | [register.md](./register.md) | P2 |
| `forgot-password` | `/forgot-password` | [forgot-password.md](./forgot-password.md) | P1 |
| `sso-complete` | `/auth/sso-complete` | [sso-complete.md](./sso-complete.md) | P2 |

### PPE P0 (Tenant) ✅

ลำดับ user journey: Locations → Cameras → Pipelines (preset) → Live → Events → Settings notifications — ดู [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md) + [ops-go-live-checklist.md](../ops-go-live-checklist.md)

| # | id | Route | เอกสาร |
|---|-----|-------|--------|
| 1 | `locations` | `/app/locations` | [locations.md](./locations.md) |
| 2 | `cameras-list` | `/app/cameras/list` | [cameras-list.md](./cameras-list.md) |
| 3 | `pipelines` | `/app/pipelines` | [pipelines.md](./pipelines.md) |
| 4 | `live-stream` | `/app/live/:pipelineId` | [live-stream.md](./live-stream.md) |
| 5 | `events` | `/app/events` | [events.md](./events.md) |
| 6 | `settings-notifications` | `/app/settings/notifications` | [settings-notifications.md](./settings-notifications.md) |

Smoke อัตโนมัติ: `docker compose exec api python -m scripts.smoke_go_live --ppe-flow`

### Tenant ops ✅

| id | Route | เอกสาร | Priority |
|----|-------|--------|----------|
| `dashboard` | `/app/dashboard` | [dashboard.md](./dashboard.md) | **P1** |
| `live-overview` | `/app/live/overview` → redirect `/app/command-center` | [live-overview.md](./live-overview.md) (ยุบรวมแล้ว) | — |
| `command-center` | `/app/command-center/map` (+ `/wall`) | [command-center.md](./command-center.md) | **P0** (ops hub — Map \| Wall) |
| `analytics` | `/app/analytics` | [analytics.md](./analytics.md) | **P2** |
| `face-monitor` | `/app/face-monitor` | [face-monitor.md](./face-monitor.md) | **P2** |
| `live-wall` | `/app/command-center/wall` (legacy `/app/live/wall` → redirect) | [live-wall.md](./live-wall.md) | **P2** |
| `playback` | `/app/live/playback` | [playback.md](./playback.md) | **P2** |

### Config + AI ✅

| id | Route | เอกสาร | Priority | หมายเหตุ |
|----|-------|--------|----------|----------|
| `locations` | `/app/locations` | [locations.md](./locations.md) | **P0** | PPE #1 |
| `cameras-list` | `/app/cameras/list` | [cameras-list.md](./cameras-list.md) | **P0** | PPE #2 |
| `cameras-health` | `/app/cameras/health` | [cameras-health.md](./cameras-health.md) | P1 | |
| `camera-ingest` | `/app/cameras/ingest/:feedId` | [camera-ingest.md](./camera-ingest.md) | P2 | dynamic feedId |
| `pipelines` | `/app/pipelines` | [pipelines.md](./pipelines.md) | **P0** | PPE #3 |
| `emap` | `/app/locations/:id/map` | [emap.md](./emap.md) | P2 | |
| `algorithms` | `/app/algorithms` | [algorithms.md](./algorithms.md) | P1 | |
| `ai-models` | `/app/ai-models` | [ai-models.md](./ai-models.md) | P1 | companyAdminGuard |
| `users` | `/app/users` | [users.md](./users.md) | P1 | |
| `face-enroll` | `/app/users/:id/face` | [face-enroll.md](./face-enroll.md) | P2 | |
| `company` | `/app/company` | [company.md](./company.md) | P1 | |

### AI Studio + Settings ✅

| id | Route | เอกสาร | Priority |
|----|-------|--------|----------|
| `ai-studio-playground` | `/app/ai-studio/playground` | [ai-studio-playground.md](./ai-studio-playground.md) | P2 |
| `ai-studio-datasets` | `/app/ai-studio/datasets` | [ai-studio-datasets.md](./ai-studio-datasets.md) | P2 |
| `ai-studio-training` | `/app/ai-studio/training` | [ai-studio-training.md](./ai-studio-training.md) | P2 |
| `ai-studio-compare` | `/app/ai-studio/compare` | [ai-studio-compare.md](./ai-studio-compare.md) | P2 |
| `settings-notifications` | `/app/settings/notifications` | [settings-notifications.md](./settings-notifications.md) | **P0** | (PPE #6) |
| `settings-integration` | `/app/settings/integration` | [settings-integration.md](./settings-integration.md) | P2 |
| `settings-enterprise` | `/app/settings/enterprise` | [settings-enterprise.md](./settings-enterprise.md) | P2 |
| `settings-retention` | `/app/settings/retention` | [settings-retention.md](./settings-retention.md) | P1 |

### Platform + Error ✅

| id | Route | เอกสาร | Priority |
|----|-------|--------|----------|
| `superadmin-companies` | `/superadmin/companies` | [superadmin-companies.md](./superadmin-companies.md) | **P0** |
| `superadmin-users` | `/superadmin/users` | [superadmin-users.md](./superadmin-users.md) | P1 |
| `superadmin-models` | `/superadmin/models` | [superadmin-models.md](./superadmin-models.md) | **P0** |
| `superadmin-observability` | `/superadmin/observability` | [superadmin-observability.md](./superadmin-observability.md) | P1 |
| `superadmin-audit` | `/superadmin/audit-logs` | [superadmin-audit.md](./superadmin-audit.md) | P1 |
| `superadmin-flags` | `/superadmin/feature-flags` | [superadmin-flags.md](./superadmin-flags.md) | P2 |
| `error-404` | `**` | [error-404.md](./error-404.md) | P2 |
| `error-403` | `/error/403` | [error-403.md](./error-403.md) | P2 |
| `error-500` | `/error/500` | [error-500.md](./error-500.md) | P2 |

### Optional / Extended ✅

| id | Route | เอกสาร | Priority |
|----|-------|--------|----------|
| `superadmin-logs` | `/superadmin/logs` | [superadmin-logs.md](./superadmin-logs.md) | P1 |
| `superadmin-docs` | `/superadmin/docs/*` | [superadmin-docs.md](./superadmin-docs.md) | P2 |
| `settings-ai` | `/app/settings/ai` | [settings-ai.md](./settings-ai.md) | P1 |
| `settings-security` | `/app/settings/security` | [settings-security.md](./settings-security.md) | P1 |
| `settings-worker` | `/app/settings/worker` | [settings-worker.md](./settings-worker.md) | P1 |
| `settings-api-keys` | `/app/settings/api-keys` | [settings-api-keys.md](./settings-api-keys.md) | P1 |
| `settings-data-exports` | `/app/settings/data-exports` | [settings-data-exports.md](./settings-data-exports.md) | P2 |
| `settings-delivery-logs` | `/app/settings/delivery-logs` | [settings-delivery-logs.md](./settings-delivery-logs.md) | P2 |
| `ai-studio-drift-alerts` | `/app/ai-studio/drift-alerts` | [ai-studio-drift-alerts.md](./ai-studio-drift-alerts.md) | P2 |
| `ai-studio-dataset-detail` | `/app/ai-studio/datasets/:id` | [ai-studio-dataset-detail.md](./ai-studio-dataset-detail.md) | P2 |
| `ai-studio-annotation-editor` | `/app/ai-studio/datasets/:id/annotate/:imageIndex` | [ai-studio-annotation-editor.md](./ai-studio-annotation-editor.md) | P2 |
| `ai-studio-training-detail` | `/app/ai-studio/training/:id` | [ai-studio-training-detail.md](./ai-studio-training-detail.md) | P2 |
| `profile` | `/app/profile` · `/superadmin/profile` | [profile.md](./profile.md) | P1 |

---

## Rollout screen specs — **ครบ (~50 หน้าใน Product Hub `SCREENS`)**

Public · PPE · Ops · Config · AI Studio/Settings · Platform · Error — ดูตารางด้านบน

---

## ลิงก์ที่เกี่ยวข้อง

- [Product Hub README](../product-hub/README.md)
- [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md) — pipelines ละเอียด
- [คู่มือลูกค้า-SaaS-PPE.md](../คู่มือลูกค้า-SaaS-PPE.md)
- [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md)
- [frontend-ui-chrome.md](../frontend-ui-chrome.md)
