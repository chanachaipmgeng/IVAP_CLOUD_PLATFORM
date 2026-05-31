# ดัชนีเอกสาร (ภาษาไทย)

เอกสารชุดนี้ออกแบบให้**ครอบคลุม**การทำงานของระบบตั้งแต่สถาปัตยกรรม การติดตั้ง การใช้งาน อ้างอิง API/หน้า UI ฐานข้อมูล Redis ความปลอดภัย และแก้ปัญหา

---

## เอกสารหลัก (อ่านตามลำดับแนะนำ)

| ลำดับ | เอกสาร | เนื้อหา |
|--------|--------|---------|
| 0 | [**เอกสารนำเสนอ-หลักการทำงาน.md**](./เอกสารนำเสนอ-หลักการทำงาน.md) | **สำหรับนำเสนอ** — ภาพรวม เรื่องราวการทำงาน แผน 10 สไลด์ demo |
| 0b | [**one-pager/**](./one-pager/README.md) | **PDF one-pager (A4)** — เปิด HTML → พิมพ์เป็น PDF หรือรัน `scripts/generate-one-pager-pdf.ps1` |
| 0c | **Landing page** (`/`) | หน้าแรกสาธารณะ — `frontend/src/app/features/landing/` + screenshot ที่ `frontend/src/assets/landing/` |
| 1 | [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) | ชั้นบริการ การไหลของข้อมูล (อีเวนต์ / ใบหน้า) WebSocket RBAC |
| 2 | [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) | Docker GPU/CPU db-init dev แยกส่วน checklist production |
| 3 | [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | ลำดับงาน Superadmin / Company Admin — **กล้อง → ไปป์ไลน์ (กรองตาม camera_id)**, ROI ใน pipeline dialog, การแจ้งเตือน (**อีเมล/SMTP**, LINE, Webhook, Telegram, Discord), **Export รายงาน Analytics** (Excel/PDF), พฤติกรรม WebSocket/toast |
| 4 | [คู่มือ-Face-Recognition.md](./คู่มือ-Face-Recognition.md) | ลงทะเบียนใบหน้า ตั้งค่า pipeline threshold แจ้งเตือน production checklist |
| 5 | [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) | อาการที่พบบ่อยและแนวตรวจสอบ (รวม snapshot ชี้พอร์ต 4200, พรีวิวกล้อง `browser`) |

---

## เอกสารอ้างอิงฉบับสมบูรณ์ (ค้นหาแทนที่ Swagger / โค้ด)

| เอกสาร | ใช้เมื่อต้องการ |
|--------|------------------|
| [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) | รายการ endpoint REST + WS ทุกกลุ่ม (รวม **`GET /events`** + `summary` / ฟิลด์ enriched, **`POST /events/bulk-*`**, **`POST /ai-studio/train/{id}/resume`**, **`GET /cameras/.../recordings`**) |
| [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) | พรีวิว worker, snapshot บนการ์ด, ping RTSP DESCRIBE, **`is_active`** + auto-stop pipeline, MediaMTX / RTSP / HLS; **`protocol=browser`** |
| [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md) | หน้า **`/app/pipelines`** — stat summary, table/grid, bulk/duplicate/export CSV, ROI canvas, deep-link `?camera_id=` |
| [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md) | Route, guard, โฟลเดอร์ Angular, nginx — **Playback**, **Events** (การ์ด/ตาราง + สรุปสถานะ), **AI Studio Training** (การ์ด + ตัวกรอง) |
| [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md) | ตารางหลัก, migrations **001 → 023** (Alembic head **`023_cameras_preview_image`**), snapshot thumbnail, `training_jobs` snapshots |
| [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) | `.env`, worker settings, คีย์ Redis, พอร์ต, volumes — รวม **feature flags ใหม่** (Triton/Kafka/ClickHouse/MediaMTX/HW decode) และ Kafka topics |
| [ความปลอดภัยและการปฏิบัติการ.md](./ความปลอดภัยและการปฏิบัติการ.md) | JWT, CORS, rate limit, backup, upgrade, scale |
| [โครงสร้างโฟลเดอร์-Repository.md](./โครงสร้างโฟลเดอร์-Repository.md) | แผนที่ repo ระดับสูง |
| [QA-ใบหน้า-face-recognition.md](./QA-ใบหน้า-face-recognition.md) | เช็คลิสต์ทดสอบ Face Monitor / enrollment / worker |

---

## แผนพัฒนาและ Roadmap

| เอกสาร | ใช้เมื่อต้องการ |
|--------|------------------|
| [แผนพัฒนาระบบ.md](./แผนพัฒนาระบบ.md) | Roadmap 6 เฟส ✅ ดำเนินการเสร็จทั้งหมด — บั๊ก, ประสิทธิภาพ, ฟีเจอร์, production, testing, enhancement |
| [gap_analysis.md](../gap_analysis.md) (ราก repo, EN+ตารางไทย) | **Sync กับโค้ดล่าสุด** — ฟีเจอร์ที่ทำแล้ว (video wall slot player, การ์ดกล้อง+HLS, pipeline heartbeat, ฯลฯ) / ช่องว่างที่เหลือ / priority matrix |
| `.cursor/plans/enterprise_gaps_closure_bca11c99.plan.md` | Enterprise Architecture Gaps Closure — แผน 7 เฟส (Heatmap cache + GIN + @defer + virtual scroll + InsightFace batch + dev compose; events partition + MV; MediaMTX + PyAV HW decode; Triton; Kafka; ClickHouse; NgRx SignalStore) ✅ **ดำเนินการเสร็จทั้งหมด** |

---

## เอกสารภาษาอังกฤษและกฎสำหรับผู้พัฒนา

- [README.md](../README.md) ที่รากโปรเจ็กต์ — Quick start, ตาราง API/route แบบย่อ (EN); อ้างอิง **gap_analysis.md** สำหรับสถานะฟีเจอร์ล่าสุด
- โฟลเดอร์ `.cursor/rules/` — มาตรฐานโค้ดและบริบทสำหรับ IDE/AI (อัปเดต Enterprise Architecture Gaps Closure ครบ):
  - **`project-overview.mdc`** — สถาปัตยกรรมรวม + feature flags
  - **`python-backend.mdc`** — services ใหม่ (`spatial_analytics_service`, `events_partition_maintenance`, `heatmap_mv_refresh`, `kafka_broker`, `clickhouse_client`)
  - **`api-endpoints.mdc`** — endpoint + background tasks ใน lifespan
  - **`database-models.mdc`** — migrations 008–010 + partition guidance
  - **`ai-worker.mdc`** — `hw_video_capture`, `mediamtx_publisher`, `triton_client`, `kafka_publisher`
  - **`angular-frontend.mdc`** — `@defer`, virtual scroll, NgRx SignalStore
  - **`testing.mdc`** — `test_enterprise_phases.py` (13 tests) + ยอดรวม 193 pytest
