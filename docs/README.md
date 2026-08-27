# ดัชนีเอกสาร (ภาษาไทย)

เอกสารชุดนี้ออกแบบให้**ครอบคลุม**การทำงานของระบบตั้งแต่สถาปัตยกรรม การติดตั้ง การใช้งาน อ้างอิง API/หน้า UI ฐานข้อมูล Redis ความปลอดภัย และแก้ปัญหา

**อัปเดตล่าสุด:** มิ.ย. 2569 (Dashboard realtime/insights, screen specs 53 หน้า, M3 toolbar)

---

## เอกสารหลัก (อ่านตามลำดับแนะนำ)

| ลำดับ | เอกสาร | เนื้อหา |
|--------|--------|---------|
| 0 | [**product-hub/ivap-product-overview.html**](./product-hub/ivap-product-overview.html) | **Product Hub** — Overview, Architecture, **34 snapshot** + hover; แคป [`capture-product-hub-screenshots.ps1`](../scripts/capture-product-hub-screenshots.ps1) |
| 0a | [**screens/README.md**](./screens/README.md) | **Screen specs** — **53 หน้า** (ครบ rollout + optional + profile) |
| 0b | [**plan-hub/ivap-plan-kanban.html**](./plan-hub/ivap-plan-kanban.html) | **Kanban รวมแผน** — ลากสถานะ, กรองแทร็ก, ส่งออก JSON ([คู่มือ](./plan-hub/README.md)) |
| 0c | [**one-pager/**](./one-pager/README.md) | **PDF one-pager (A4)** — เปิด HTML → พิมพ์เป็น PDF |
| 0d | [**เอกสารนำเสนอ-หลักการทำงาน.md**](./เอกสารนำเสนอ-หลักการทำงาน.md) | **สำหรับนำเสนอ** — เรื่องราวการทำงาน + แผน 10 สไลด์ demo (รายละเอียดหน้าจอ → Product Hub) |
| 1 | [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) | ชั้นบริการ การไหลของข้อมูล (อีเวนต์ / ใบหน้า) WebSocket RBAC |
| 2 | [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) | Docker GPU/CPU db-init dev แยกส่วน checklist production |
| 3 | [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | Superadmin / Company Admin — **custom roles (§1b)**, กล้อง → ไปป์ไลน์, ROI, แจ้งเตือน, Analytics export |
| 4 | [คู่มือ-Face-Recognition.md](./คู่มือ-Face-Recognition.md) | ลงทะเบียนใบหน้า pipeline threshold production checklist |
| 4b | [**แนวทางเทรนโมเดล-SaaS-PPE.md**](./แนวทางเทรนโมเดล-SaaS-PPE.md) | **ขาย SaaS PPE ไทย** — แผนเทรนโมเดลเป็นขั้น 0–5, template pipeline, แพ็ก Starter/Pro/Site |
| 4c | [**checklist-ก่อน-lูกค้าเจ้าแรก-SaaS-PPE.md**](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md) | **Go-live ลูกค้ารายแรก** — infra, โมเดล, ฟีเจอร์ P0/P1, หน้าจอ, smoke test, เอกสาร |
| 4c2 | [**audit-หน้าจอทั้งระบบ.md**](./audit-หน้าจอทั้งระบบ.md) | **Audit หน้าจอครบ** — วัตถุประสงค์/ฟังก์ชันทุก route, user journey PPE, checklist ก่อนทำคู่มือ |
| 4c3 | [**ui-audit-findings-th.md**](./ui-audit-findings-th.md) | **ผลตรวจ UI บนเว็บจริง** — ชิด/ซ้อน/ปุ่ม/ฟิลด์ + ภาพ `ui-audit-screenshots/` |
| 4e | [**คู่มือลูกค้า-SaaS-PPE.md**](./คู่มือลูกค้า-SaaS-PPE.md) | **มอบลูกค้า (draft)** — กล้อง → pipeline PPE → Live/Events/แจ้งเตือน · กรอก SLA `【FILL】` |
| 4f | [**runbook-support-SaaS-PPE.md**](./runbook-support-SaaS-PPE.md) | **Support ops (draft)** — pipeline ไม่ start, offline, false alarm · escalation §0.1 |
| 4g | [**ops-go-live-checklist.md**](./ops-go-live-checklist.md) | **Ops P0** — deploy/secrets/TLS/RTSP/smoke/soak ก่อนเปิดลูกค้า |
| 4g2 | [**perf-capacity-p2.md**](./perf-capacity-p2.md) | **Capacity P2** — soak 4–8 cams / 24h, chaos auto-resume, k6 nightly, ivfflat 045, pipeline uptime SLO 99.5% |
| 4h | [**สัญญา-SaaS-PPE-ข้อจำกัด-AI.md**](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) | **ร่างสัญญา** — ข้อจำกัด AI, PDPA, SLA (รอ counsel) |
| 4d | [**แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md**](./แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md) | **แผนพัฒนา** — provision tenant, pipeline preset API, onboarding UX, tests (DoD โค้ดปิดแล้ว) |
| 5 | [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) | อาการที่พบบ่อย + **pytest / ruff / SQLite test gotchas** |

---

## เอกสารอ้างอิงฉบับสมบูรณ์

| เอกสาร | ใช้เมื่อต้องการ |
|--------|------------------|
| [**frontend-ui-chrome.md**](./frontend-ui-chrome.md) | **UI มาตรฐาน** — M3 app shell (`.ivap-app-shell`), `.ivap-panel`, toolbars, **`app-ivap-paginator`**, **`ivapField`**, hybrid **`ivap-brand-motion`**, dialog/toastr defaults |
| [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) | REST + WS ทุกกลุ่ม (pipelines bulk/duplicate/summary, cameras ping/preview-image, training resume) |
| [api-versioning.md](./api-versioning.md) | URI `/api/v1`, OpenAPI gates, กลยุทธ์ v2 |
| [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) | snapshot grid, ping, `pipelines_stopped`, browser / RTSP / HLS |
| [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) | **`/app/pipelines`** — summary, bulk, duplicate, export CSV **+ Excel**, ROI canvas, saved views |
| [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md) | Route, guard, nginx, component map |
| [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md) | ตาราง, migrations **001 → 044**, Alembic head **`044_geo_coordinates`** |
| [**media-storage-s3.md**](./media-storage-s3.md) | Primary media `get_media_storage` local\|S3 — API Phase 2 (logos/avatars/sounds/floor plans/previews); worker snaps/clips ยัง local |
| [**data-integration-blueprint.md**](./data-integration-blueprint.md) | **Data Integration** Phases 1–6 — webhooks, Kafka, batch, multipart/S3 media |
| [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) | `.env`, feature flags, Redis keys, volumes |
| [ความปลอดภัยและการปฏิบัติการ.md](./ความปลอดภัยและการปฏิบัติการ.md) | JWT, CORS, backup, upgrade |
| [โครงสร้างโฟลเดอร์-Repository.md](./โครงสร้างโฟลเดอร์-Repository.md) | แผนที่ repo |
| [QA-ใบหน้า-face-recognition.md](./QA-ใบหน้า-face-recognition.md) | เช็คลิสต์ Face Monitor / enrollment |

---

## Roadmap และสถานะ

| เอกสาร | ใช้เมื่อ |
|--------|----------|
| [enterprise-schema-migration.md](./enterprise-schema-migration.md) | **แผน migration Enterprise P1–P5b** + **Auth/RBAC Phases 6–10b** (JWT permissions, saved views, retention, Settings UI) |
| [gap_analysis.md](../gap_analysis.md) | **สรุปสั้น** ฟีเจอร์ที่ทำแล้ว / backlog (snapshot เดียว — ไม่มี audit แยก) |

---

## เอกสารภาษาอังกฤษและกฎสำหรับผู้พัฒนา

- [README.md](../README.md) — Quick start (EN)
- [AGENTS.md](../AGENTS.md) — คำสั่ง dev, pytest, ruff
- `.cursor/rules/` — มาตรฐานโค้ด (sync กับโค้ด):
  - **`project-overview.mdc`** — สถาปัตยกรรม + **~440 pytest** + Data Integration + Product/Plan Hub
  - **`product-hub.mdc`** — `SCREENS`, snapshot script, แก้ `ivap-product-overview.html`
  - **`angular-frontend.mdc`** / **`angular-frontend-core.mdc`** — M3 shell + brand motion, กล้อง / pipelines / live
  - **`testing.mdc`** — SQLite fixtures, `uuid_generate_v4` stub, `audit_logs` ใน metadata
  - **`python-backend.mdc`**, **`api-endpoints.mdc`**, **`ai-worker.mdc`**, **`enterprise-platform.mdc`**
- `.cursor/skills/` — **`ivap-full-stack`**, **`enterprise-platform`**, **`ai-studio-gpu-training`**

### เอกสารที่ถอดแล้ว (ไม่ใช้)

`SRS-backlog-priority.md`, `frontend_audit.md`, `system_architecture_analysis.md`, `pipeline_ws_deep_audit.md`, **`implementation_plan.md`** (แผน Enterprise ต้นฉบับ — ฟีเจอร์ส่วนใหญ่ implement แล้ว), **`แผนพัฒนาระบบ.md`** (ประวัติ Phase 1–10 — ดู **`gap_analysis.md`** + **`enterprise-schema-migration.md`** แทน), แผน `.cursor/plans/enterprise_gaps_closure_*` (เสร็จแล้ว)
