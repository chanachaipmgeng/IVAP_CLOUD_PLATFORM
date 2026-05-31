# Enterprise Schema Migration Plan

> **อัปเดต:** พ.ค. 2569 · Alembic head หลังชุดแรก: **`025_enterprise_pipeline_ops`**

แผนนี้อ้างอิงการวิเคราะห์ schema สำหรับ IVAP Multi-Tenant SaaS — แบ่งเป็น 5 phase ตามผลกระทบและความเสี่ยง

---

## สถานะการดำเนินการ

| Phase | Revision | สถานะ | เนื้อหา |
|-------|----------|--------|---------|
| **P1** | `024_enterprise_tenant_quotas` | ✅ ชุดแรก | โควต้า tenant + `retention_policy` |
| **P2** | `025_enterprise_pipeline_ops` | ✅ ชุดแรก | Pipeline ops + `pipeline_run_log` |
| **P3** | `026_*` (วางแผน) | 📋 | Camera connectivity persist + `stream_credentials` |
| **P4** | `027_*` (วางแผน) | 📋 | Event traceability + `notification_deliveries` |
| **P5** | `028_*` (วางแผน) | 📋 | RBAC / SSO / `data_export_jobs` |

---

## P1 — Tenant quotas & retention (`024`)

### ตาราง `companies` — คอลัมน์ใหม่

| คอลัมน์ | ชนิด | Default | หมายเหตุ |
|---------|------|---------|----------|
| `plan_tier` | `VARCHAR(32)` | `standard` | `starter` / `standard` / `pro` / `enterprise` |
| `max_cameras` | `INTEGER` NULL | NULL | NULL = ไม่จำกัด |
| `max_pipelines` | `INTEGER` NULL | NULL | NULL = ไม่จำกัด |
| `max_concurrent_running_pipelines` | `INTEGER` | `10` | แทน hard-code ใน `start_pipeline` |
| `max_storage_bytes` | `BIGINT` NULL | NULL | สำหรับ billing ภายหลัง |
| `default_timezone` | `VARCHAR(64)` | `Asia/Bangkok` | analytics / schedule |
| `feature_overrides` | `JSONB` NULL | NULL | override flag ราย tenant |

### ตาราง `company_settings` — คอลัมน์ใหม่

| คอลัมน์ | ชนิด | รูปแบบ JSON |
|---------|------|-------------|
| `retention_policy` | `JSONB` NULL | `{ "events_days": 30, "clips_days": 30, "snapshots_days": 30, "recordings_days": 30 }` |

**พฤติกรรม:** ถ้า `retention_policy` เป็น NULL → worker ใช้ `DATA_RETENTION_DAYS` (env global). ถ้ามีค่า → cleanup แยกตาม `company_id`.

**Enforcement (API):**

- `create_camera` → `assert_can_add_camera`
- `create_pipeline` / `duplicate` → `assert_can_add_pipeline`
- `start_pipeline` → `assert_can_start_pipeline` (นับ running ต่อ tenant)

**Superadmin:** แก้โควต้าผ่าน `PUT /superadmin/companies/{id}` (`CompanyUpdate` ขยายฟิลด์)

---

## P2 — Pipeline operations (`025`)

### ตาราง `pipelines` — คอลัมน์ใหม่

| คอลัมน์ | ชนิด | หมายเหตุ |
|---------|------|----------|
| `name` | `VARCHAR(255)` NULL | แสดงใน list/export; auto จาก camera + model ถ้าไม่ระบุ |
| `company_id` | `UUID` FK → `companies` | denormalize + index; backfill จาก `cameras` |
| `last_error_message` | `TEXT` NULL | จาก worker fatal error |
| `last_error_at` | `TIMESTAMPTZ` NULL | |
| `last_started_at` | `TIMESTAMPTZ` NULL | |
| `last_stopped_at` | `TIMESTAMPTZ` NULL | |
| `started_by_user_id` | `UUID` FK → `users` NULL | ผู้กด Start ล่าสุด |
| `active_ai_model_version_id` | `UUID` FK → `ai_model_versions` NULL | weight ที่รันอยู่ |
| `config_hash` | `VARCHAR(64)` NULL | SHA-256 ของ `ai_config` |

### ตารางใหม่ `pipeline_run_log`

| คอลัมน์ | ชนิด | หมายเหตุ |
|---------|------|----------|
| `id` | UUID PK | |
| `pipeline_id` | UUID FK CASCADE | |
| `company_id` | UUID FK CASCADE | |
| `action` | `VARCHAR(20)` | `start` / `stop` / `error` |
| `status` | `VARCHAR(20)` | `running` / `stopped` / `error` |
| `user_id` | UUID FK NULL | API-initiated |
| `worker_id` | `VARCHAR(64)` NULL | inference worker |
| `ai_model_version_id` | UUID FK NULL | |
| `error_message` | `TEXT` NULL | |
| `detail` | `JSONB` NULL | |
| `created_at` | `TIMESTAMPTZ` | |

**API:** `GET /pipelines/{id}/run-log?limit=50`

**Worker:** `persist_pipeline_row_status` บันทึก `last_error_*` + run log แถว `error`

---

## P3 — Camera ops & credentials (วางแผน)

### `cameras`

- `last_ping_at`, `connectivity_status`, `last_ping_latency_ms`, `external_id`, `tags` JSONB

### ตารางใหม่ `stream_credentials`

- `camera_id`, encrypted credential blob, `rotated_at` — แยก password ออกจาก `stream_url`

---

## P4 — Event traceability & notifications (วางแผน)

### `events`

- `ai_model_version_id`, `dedup_key`, `severity`, `assigned_to`, `sla_due_at`

### ตารางใหม่ `notification_deliveries`

- บันทึกการส่งแจ้งเตือนต่อ channel (success/fail/latency)

---

## P5 — Governance (วางแผน)

- `roles` + `role_permissions` + `user_role_assignments`
- `sso_providers` ต่อ company
- `data_export_jobs` (GDPR)
- `saved_views` (filter presets UI)
- `worker_nodes` (fleet registry)

---

## ตารางที่มีแล้ว — เน้น wiring (ไม่สร้างซ้ำ)

| ตาราง | ใช้เมื่อ |
|-------|----------|
| `ai_model_versions` | rollback + `active_ai_model_version_id` |
| `model_promotion_gates` | shadow promote |
| `model_drift_alerts` | MLOps alert |
| `camera_health_scores` | NOC dashboard |
| `event_feedback` | SOC → dataset |
| `shadow_detections` | A/B offline |
| `audit_logs` | เสริม `request_id` ใน P5 |

---

## Checklist หลัง migration

```bash
cd backend && alembic upgrade head
cd backend && pytest tests/test_enterprise_quotas.py tests/test_pipelines.py -q
```

- [ ] Backfill `pipelines.company_id` ครบ (migration 025)
- [ ] Superadmin ตั้ง `max_pipelines` ทดสอบ create เกินโควต้า → 400
- [ ] Start pipeline → มีแถวใน `pipeline_run_log`
- [ ] Worker error → `pipelines.last_error_message` อัปเดต

---

## อ้างอิง

- [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md)
- `.cursor/rules/enterprise-platform.mdc`
- `.cursor/skills/enterprise-platform/SKILL.md`
