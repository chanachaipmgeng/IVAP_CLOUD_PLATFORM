# IVAP — สถานะฟีเจอร์ (สรุป)

> **อัปเดต:** พ.ค. 2569 · เอกสารฉบับเต็ม: [docs/README.md](docs/README.md)

ชุดเอกสารนี้แทนที่ไฟล์ gap analysis / audit เก่า (ลบแล้ว) — ใช้ตารางด้านล่างเป็น snapshot สั้น ๆ เท่านั้น

---

## ✅ ทำแล้ว (ไฮไลต์ล่าสุด)

| พื้นที่ | รายละเอียด |
|--------|-------------|
| **กล้อง** | ตาราง/กริด snapshot (`preview_image_url`), ping RTSP DESCRIBE/HTTP HEAD, `is_active` แยก connectivity, auto-stop pipeline เมื่อแก้ URL, chip → `/app/pipelines?camera_id=` |
| **ไปป์ไลน์** | list `summary`, bulk/duplicate/export CSV **+ Excel**, ROI ใน dialog เท่านั้น, grid live thumb (4/หน้า) — [docs/ไปป์ไลน์-UX-และ-ROI.md](docs/ไปป์ไลน์-UX-และ-ROI.md) |
| **Live** | worker publish วิดีโอก่อน AI, `stream_meta` + client overlay (`bbox_overlay` **บังคับ ON**), sibling pipeline banner |
| **Enterprise schema** | quotas, pipeline ops, stream credentials, event trace, governance tables (024–028) |
| **RBAC** | `ENABLE_RBAC_AUTH=1`, `require_permission` rollout, custom role CRUD, JWT **`assigned_role_code`** + **`permissions[]`**, platform role filter จาก RBAC — [docs/enterprise-schema-migration.md](docs/enterprise-schema-migration.md) Phases 6–10 |
| **Enterprise ops** | export worker, SSO (flag), saved views บน Events / Pipelines / Cameras, worker nodes registry, **media retention** (`snapshots_days` / `clips_days` + orphan sweep) |
| **DB** | Alembic head **`029_rbac_backfill`** (001–029) |
| **Tests** | **290+** pytest (SQLite in-memory); `cd backend && ruff check app/` |

---

## 📋 Backlog (ต่ำ / อนาคต)

- Playground / export volume cleanup ใน retention loop (snapshots + clips + recordings + event rows ครบแล้ว)

---

## อ้างอิงสำหรับ dev

| แหล่ง | ใช้เมื่อ |
|-------|----------|
| `.cursor/rules/project-overview.mdc` | สถาปัตยกรรม + feature flags |
| `.cursor/skills/ivap-full-stack/SKILL.md` | checklist กล้อง / pipelines / live / RBAC |
| `docs/enterprise-schema-migration.md` | migration + RBAC phases |
| `docs/การแก้ปัญหาเบื้องต้น.md` | troubleshooting + pytest/ruff |
