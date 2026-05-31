# IVAP — สถานะฟีเจอร์ (สรุป)

> **อัปเดต:** พ.ค. 2569 · เอกสารฉบับเต็ม: [docs/README.md](docs/README.md)

ชุดเอกสารนี้แทนที่ไฟล์ gap analysis / audit เก่า (ลบแล้ว) — ใช้ตารางด้านล่างเป็น snapshot สั้น ๆ เท่านั้น

---

## ✅ ทำแล้ว (ไฮไลต์ล่าสุด)

| พื้นที่ | รายละเอียด |
|--------|-------------|
| **กล้อง** | ตาราง/กริด snapshot (`preview_image_url`), ping RTSP DESCRIBE/HTTP HEAD, `is_active` แยก connectivity, auto-stop pipeline เมื่อแก้ URL, chip → `/app/pipelines?camera_id=` |
| **ไปป์ไลน์** | list `summary`, bulk/duplicate/export CSV, ROI ใน dialog เท่านั้น, grid live thumb (4/หน้า) — [docs/ไปป์ไลน์-UX-และ-ROI.md](docs/ไปป์ไลน์-UX-และ-ROI.md) |
| **Live** | worker publish วิดีโอก่อน AI, `stream_meta` + client overlay (`bbox_overlay` **บังคับ ON** ไม่มี toggle UI), sibling pipeline banner |
| **Enterprise** | partition events, heatmap MV, optional Triton/Kafka/ClickHouse/MediaMTX, model versioning + rollback |
| **DB** | Alembic head **`023_cameras_preview_image`** (022 `algorithm_code`, 023 `preview_image_url`) |
| **Tests** | **279** pytest (SQLite in-memory); `backend/pyproject.toml` + `ruff check app/` จาก **`backend/`** |

---

## 📋 Backlog (ต่ำ / อนาคต)

- Clip lifecycle / data retention policy อัตโนมัติ
- Excel export จากหน้า pipelines (CSV มีแล้ว)
- Saved views / filter presets บน list ขนาดใหญ่

---

## อ้างอิงสำหรับ dev

| แหล่ง | ใช้เมื่อ |
|-------|----------|
| `.cursor/rules/project-overview.mdc` | สถาปัตยกรรม + feature flags |
| `.cursor/skills/ivap-full-stack/SKILL.md` | checklist กล้อง / pipelines / live |
| `docs/การแก้ปัญหาเบื้องต้น.md` | troubleshooting + pytest/ruff |
