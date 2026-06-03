# ดัชนีเอกสาร (ภาษาไทย)

เอกสารชุดนี้ออกแบบให้**ครอบคลุม**การทำงานของระบบตั้งแต่สถาปัตยกรรม การติดตั้ง การใช้งาน อ้างอิง API/หน้า UI ฐานข้อมูล Redis ความปลอดภัย และแก้ปัญหา

**อัปเดตล่าสุด:** มิ.ย. 2569 (Data Integration Phases 1–6, multipart/S3 media, Alembic **036**, pytest **389**)

---

## เอกสารหลัก (อ่านตามลำดับแนะนำ)

| ลำดับ | เอกสาร | เนื้อหา |
|--------|--------|---------|
| 0 | [**เอกสารนำเสนอ-หลักการทำงาน.md**](./เอกสารนำเสนอ-หลักการทำงาน.md) | **สำหรับนำเสนอ** — ภาพรวม เรื่องราวการทำงาน แผน 10 สไลด์ demo |
| 0b | [**one-pager/**](./one-pager/README.md) | **PDF one-pager (A4)** — เปิด HTML → พิมพ์เป็น PDF |
| 0c | [**plan-hub/ivap-plan-kanban.html**](./plan-hub/ivap-plan-kanban.html) | **Kanban รวมแผน** — ลากสถานะ, กรองแทร็ก, ส่งออก JSON ([คู่มือ](./plan-hub/README.md)) |
| 0d | [**product-hub/ivap-product-overview.html**](./product-hub/ivap-product-overview.html) | **Product Hub** — Overview, Architecture, Tech Stack, ฟีเจอร์หลัก, **29 snapshot** + hover (วัตถุประสงค์/การใช้งาน); แคป [`capture-product-hub-screenshots.ps1`](../scripts/capture-product-hub-screenshots.ps1) ([คู่มือ](./product-hub/README.md)) |
| 1 | [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) | ชั้นบริการ การไหลของข้อมูล (อีเวนต์ / ใบหน้า) WebSocket RBAC |
| 2 | [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) | Docker GPU/CPU db-init dev แยกส่วน checklist production |
| 3 | [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | Superadmin / Company Admin — **custom roles (§1b)**, กล้อง → ไปป์ไลน์, ROI, แจ้งเตือน, Analytics export |
| 4 | [คู่มือ-Face-Recognition.md](./คู่มือ-Face-Recognition.md) | ลงทะเบียนใบหน้า pipeline threshold production checklist |
| 4b | [**แนวทางเทรนโมเดล-SaaS-PPE.md**](./แนวทางเทรนโมเดล-SaaS-PPE.md) | **ขาย SaaS PPE ไทย** — แผนเทรนโมเดลเป็นขั้น 0–5, template pipeline, แพ็ก Starter/Pro/Site |
| 4c | [**checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md**](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md) | **Go-live ลูกค้ารายแรก** — infra, โมเดล, ฟีเจอร์ P0/P1, หน้าจอ, smoke test, เอกสาร |
| 4d | [**แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md**](./แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md) | **แผนพัฒนา** — provision tenant, pipeline preset API, onboarding UX, tests, ลำดับ 4 สัปดาห์ |
| 5 | [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) | อาการที่พบบ่อย + **pytest / ruff / SQLite test gotchas** |

---

## เอกสารอ้างอิงฉบับสมบูรณ์

| เอกสาร | ใช้เมื่อต้องการ |
|--------|------------------|
| [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) | REST + WS ทุกกลุ่ม (pipelines bulk/duplicate/summary, cameras ping/preview-image, training resume) |
| [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) | snapshot grid, ping, `pipelines_stopped`, browser / RTSP / HLS |
| [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) | **`/app/pipelines`** — summary, bulk, duplicate, export CSV **+ Excel**, ROI canvas, saved views |
| [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md) | Route, guard, nginx, component map |
| [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md) | ตาราง, migrations **001 → 036**, Alembic head **`036_integration_media_delivery`** |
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
| [gap_analysis.md](../gap_analysis.md) | **สรุปสั้น** ฟีเจอร์ที่ทำแล้ว / backlog (แทน audit เก่าที่ถอดแล้ว) |

---

## เอกสารภาษาอังกฤษและกฎสำหรับผู้พัฒนา

- [README.md](../README.md) — Quick start (EN)
- [AGENTS.md](../AGENTS.md) — คำสั่ง dev, pytest, ruff
- `.cursor/rules/` — มาตรฐานโค้ด (อัปเดต sync กับโค้ด):
  - **`project-overview.mdc`** — สถาปัตยกรรม + **389 pytest** + Data Integration + Product/Plan Hub
  - **`product-hub.mdc`** — `SCREENS`, snapshot script, แก้ `ivap-product-overview.html`
  - **`angular-frontend.mdc`** — กล้อง / pipelines / live (overlay บังคับ ON)
  - **`testing.mdc`** — SQLite fixtures, `uuid_generate_v4` stub, `audit_logs` ใน metadata
  - **`python-backend.mdc`**, **`api-endpoints.mdc`**, **`ai-worker.mdc`**, **`enterprise-platform.mdc`**
- `.cursor/skills/` — **`ivap-full-stack`**, **`enterprise-platform`**, **`ai-studio-gpu-training`**

### เอกสารที่ถอดแล้ว (ไม่ใช้)

`SRS-backlog-priority.md`, `frontend_audit.md`, `system_architecture_analysis.md`, `pipeline_ws_deep_audit.md`, แผน `.cursor/plans/enterprise_gaps_closure_*` (เสร็จแล้ว — ดู rules + gap_analysis แทน)
