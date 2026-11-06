# ดัชนีเอกสาร (ภาษาไทย)

เอกสารชุดนี้ออกแบบให้**ครอบคลุม**การทำงานของระบบตั้งแต่สถาปัตยกรรม การติดตั้ง การใช้งาน อ้างอิง API/หน้า UI ฐานข้อมูล Redis ความปลอดภัย และแก้ปัญหา

**อัปเดตล่าสุด:** ส.ค. 2569 (Command Center Map\|Wall, Alembic **044**, screen specs ~50 หน้า, งานค้างรวมใน [สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md))

---

## เอกสารหลัก (อ่านตามลำดับแนะนำ)

| ลำดับ | เอกสาร | เนื้อหา |
|--------|--------|---------|
| 0 | [**product-hub/ivap-product-overview.html**](./product-hub/ivap-product-overview.html) | **Product Hub** — Overview, Architecture, **~50 หน้าจอ** + snapshot + hover; แคป [`capture-product-hub-screenshots.ps1`](../scripts/capture-product-hub-screenshots.ps1) |
| 0a0 | [**screen-guide/ivap-screen-guide.html**](./screen-guide/ivap-screen-guide.html) | **คู่มือหน้าจอ** — หลัก/ลูก + แคป + วัตถุประสงค์/วิธีใช้ · กรอง role ([README](./screen-guide/README.md)) |
| 0a | [**screens/README.md**](./screens/README.md) | **Screen specs** — รายละเอียดเต็มต่อหน้า |
| 0b | [**plan-hub/ivap-plan-kanban.html**](./plan-hub/ivap-plan-kanban.html) | **Kanban รวมแผน** — ลากสถานะ, กรองแทร็ก ([คู่มือ](./plan-hub/README.md)) |
| 0c | [**สถานะงานที่เหลือ.md**](./สถานะงานที่เหลือ.md) | **งานค้าง P0/P1/P2** — ops / โมเดล / เอกสารลูกค้า (แหล่งความจริงเดียว) |
| 0c2 | [**pre-prd-verify/**](./pre-prd-verify/README.md) | **Local gate ก่อน PRD** — รายงาน HTML: containers + smoke + snapshots |
| 0d | [**one-pager/**](./one-pager/README.md) | **PDF one-pager (A4)** — เปิด HTML → พิมพ์เป็น PDF |
| 0e | [**เอกสารนำเสนอ-หลักการทำงาน.md**](./เอกสารนำเสนอ-หลักการทำงาน.md) | **สำหรับนำเสนอ** — เรื่องราว + แผน 10 สไลด์ demo |
| 1 | [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) | ชั้นบริการ การไหลของข้อมูล WebSocket RBAC |
| 2 | [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) | Docker GPU/CPU db-init checklist production |
| 3 | [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | Superadmin / Company Admin — กล้อง → ไปป์ไลน์, ROI, แจ้งเตือน |
| 4 | [คู่มือ-Face-Recognition.md](./คู่มือ-Face-Recognition.md) | ลงทะเบียนใบหน้า pipeline threshold |
| 4b | [**แนวทางเทรนโมเดล-SaaS-PPE.md**](./แนวทางเทรนโมเดล-SaaS-PPE.md) | แผนเทรนโมเดลขั้น 0–5, แพ็ก Starter/Pro/Site |
| 4c | [**ops-go-live-checklist.md**](./ops-go-live-checklist.md) | **Ops P0** — deploy/secrets/TLS/RTSP/smoke/soak ก่อนเปิดลูกค้า |
| 4e | [**คู่มือลูกค้า-SaaS-PPE.md**](./คู่มือลูกค้า-SaaS-PPE.md) | มอบลูกค้า (draft) — กรอก SLA `【FILL】` |
| 4f | [**runbook-support-SaaS-PPE.md**](./runbook-support-SaaS-PPE.md) | Support ops (draft) — escalation §0.1 |
| 4h | [**สัญญา-SaaS-PPE-ข้อจำกัด-AI.md**](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) | ร่างสัญญา — ข้อจำกัด AI, PDPA, SLA (รอ counsel) |
| 5 | [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) | อาการที่พบบ่อย + pytest / ruff / SQLite gotchas |

---

## เอกสารอ้างอิงฉบับสมบูรณ์

| เอกสาร | ใช้เมื่อต้องการ |
|--------|------------------|
| [**frontend-ui-chrome.md**](./frontend-ui-chrome.md) | **UI มาตรฐาน** — M3 app shell, toolbars, `ivapField`, hybrid brand motion |
| [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) | REST + WS ทุกกลุ่ม |
| [api-versioning.md](./api-versioning.md) | URI `/api/v1`, OpenAPI gates |
| [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) | snapshot grid, ping, browser / RTSP / HLS |
| [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) | `/app/pipelines` — summary, bulk, ROI, saved views |
| [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md) | Route, guard, nginx, component map |
| [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md) | ตาราง, migrations **001 → 045**, Alembic head **`045_model_registry_governance`** |
| [**media-storage-s3.md**](./media-storage-s3.md) | Primary media `get_media_storage` local\|S3 |
| [**model-registry.md**](./model-registry.md) | Model registry (`ai_model_versions`) + worker S3 media · [model-cards/TEMPLATE.md](./model-cards/TEMPLATE.md) |
| [**data-integration-blueprint.md**](./data-integration-blueprint.md) | Data Integration Phases 1–6 (implement แล้ว) |
| [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) | `.env`, feature flags, Redis keys |
| [ความปลอดภัยและการปฏิบัติการ.md](./ความปลอดภัยและการปฏิบัติการ.md) | JWT, CORS, backup, upgrade |
| [โครงสร้างโฟลเดอร์-Repository.md](./โครงสร้างโฟลเดอร์-Repository.md) | แผนที่ repo |
| [QA-ใบหน้า-face-recognition.md](./QA-ใบหน้า-face-recognition.md) | เช็คลิสต์ Face Monitor / enrollment |
| [enterprise-schema-migration.md](./enterprise-schema-migration.md) | ประวัติ migration Enterprise + RBAC Phases 6–10 |
| [security-whitepaper.md](./security-whitepaper.md) | Security questionnaire / posture |
| [pdpa/](./pdpa/) | DPA template, retention, DSR (รอ counsel) |

---

## เอกสารภาษาอังกฤษและกฎสำหรับผู้พัฒนา

- [README.md](../README.md) — Quick start (EN)
- [AGENTS.md](../AGENTS.md) — คำสั่ง dev, pytest, ruff
- `.cursor/rules/` — มาตรฐานโค้ด (sync กับโค้ด):
  - **`project-overview.mdc`** — สถาปัตยกรรม + **~537+ pytest** + Data Integration + Product/Plan Hub
  - **`product-hub.mdc`** — `SCREENS`, snapshot script
  - **`saas-ppe-go-live.mdc`** — go-live: [สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md) + ops + เทรนโมเดล
  - **`angular-frontend.mdc`** / **`python-backend.mdc`** / **`ai-worker.mdc`** / **`enterprise-platform.mdc`** / **`testing.mdc`**
- `.cursor/skills/` — **`ivap-full-stack`**, **`enterprise-platform`**, **`ai-studio-gpu-training`**

### เอกสารที่ถอดแล้ว (ไม่ใช้)

`gap_analysis.md`, `implementation_plan.md`, `analysis_results.md`, `แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md`, `checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md`, `audit-หน้าจอทั้งระบบ.md`, `ui-audit-findings-th.md`, `ui-audit-report.*`, `ui-audit-screenshots/`, `code-review-enterprise-checklist.md`, `SRS-backlog-priority.md`, `frontend_audit.md`, `system_architecture_analysis.md`, `pipeline_ws_deep_audit.md`, `แผนพัฒนาระบบ.md` — งานค้างดู **[สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md)**; หน้าจอดู Product Hub + `docs/screens/`
