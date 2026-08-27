# Enterprise Schema Migration Plan

> **อัปเดต:** ส.ค. 2569 · Alembic head: **`044_geo_coordinates`** (031–036 data integration; `037` company profile; `038` audit immutability; `039` UI preferences; `040` sound registry; `041` MFA TOTP; `042` tenant RLS; `043` security policy; `044` geo lat/lng)

แผนนี้อ้างอิงการวิเคราะห์ schema สำหรับ IVAP Multi-Tenant SaaS — แบ่งเป็น 5 phase ตามผลกระทบและความเสี่ยง (P1–P5b ปิดแล้ว; 041–044 เป็น hardening ต่อเนื่อง)

---

## สถานะการดำเนินการ

| Phase | Revision | สถานะ | เนื้อหา |
|-------|----------|--------|---------|
| **P1** | `024_enterprise_tenant_quotas` | ✅ | โควต้า tenant + `retention_policy` |
| **P2** | `025_enterprise_pipeline_ops` | ✅ | Pipeline ops + `pipeline_run_log` |
| **P3** | `026_enterprise_camera_ops` | ✅ | Camera connectivity persist + `stream_credentials` |
| **P4** | `027_enterprise_event_trace` | ✅ | Event traceability + `notification_deliveries` |
| **P5** | `028_enterprise_governance` | ✅ | RBAC / SSO / `data_export_jobs` / `saved_views` / `worker_nodes` |
| **P5b** | `029_rbac_backfill` | ✅ | Marker + `scripts/backfill_rbac` (data backfill) |
| **MFA** | `041_user_mfa_totp` | ✅ | TOTP columns บน `users` |
| **RLS** | `042_tenant_rls` | ✅ | FORCE RLS `ivap_tenant_isolation` |
| **Security policy** | `043_company_security_policy` | ✅ | MFA required roles ต่อ tenant |
| **Geo** | `044_geo_coordinates` | ✅ | lat/lng บน locations/cameras (Command Center) |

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
| `retention_policy` | `JSONB` NULL | `{ "events_days": 30, "clips_days": 30, "snapshots_days": 30, "recordings_days": 30, "playground_days": 7, "exports_days": 30, "camera_streams_days": 90, "floor_plans_days": 365 }` |

**พฤติกรรม:** ถ้า `retention_policy` เป็น NULL → ใช้ `DATA_RETENTION_DAYS` (env global). ถ้ามีค่า → cleanup แยกตาม `company_id`. Enforcement อยู่ที่ **API** (`app/services/retention_policy.py`, leader-gated ใน lifespan) — ไม่ใช่ AI worker: ลบ event/recordings ตาม `events_days` / `recordings_days`, **strip media** ตาม `snapshots_days` / `clips_days` (รวม `_thumb.jpg`), **orphan sweep** ใน `SNAPSHOTS_DIR` / `CLIPS_DIR`, **playground sweep** (`PLAYGROUND_DIR`), **export cleanup** (`EXPORTS_DIR`), และ **orphan-only** สำหรับ `CAMERA_STREAMS_DIR` / `FLOOR_PLAN_DIR` / **`CAMERA_PREVIEW_DIR`** (ไฟล์ที่ไม่ถูกอ้างอิงใน `cameras.stream_url` / `locations.map_image_url` / `cameras.preview_image_url`; previews ใช้ cutoff จาก `snapshots_days`) — **datasets ไม่ถูก age-delete**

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

## P3 — Camera ops & credentials (`026`)

### `cameras`

| คอลัมน์ | ชนิด | หมายเหตุ |
|---------|------|----------|
| `last_ping_at` | TIMESTAMPTZ | จาก `GET /cameras/{id}/ping` |
| `connectivity_status` | VARCHAR(20) | `online` / `offline` / `unknown` |
| `last_ping_latency_ms` | INTEGER | ms จาก ping |
| `external_id` | VARCHAR(128) | CMMS / VMS integration |
| `tags` | JSONB | ป้ายกำกับ |

### ตาราง `stream_credentials`

| คอลัมน์ | หมายเหตุ |
|---------|----------|
| `camera_id` | UNIQUE FK |
| `credential_blob` | Fernet (SECRET_KEY) |
| `username_hint` | แสดงใน UI โดยไม่เปิด password |
| `rotated_at` | |

**API:** `PUT/GET/DELETE /cameras/{id}/stream-credentials` · ping บันทึก connectivity อัตโนมัติ

---

## P4 — Event traceability (`027`)

### `events`

| คอลัมน์ | หมายเหตุ |
|---------|----------|
| `ai_model_version_id` | FK → `ai_model_versions`; backfill จาก pipeline |
| `dedup_key` | กันซ้ำ cross-worker |
| `severity` | default `info` |
| `assigned_to` | FK → users (SOC queue) |
| `sla_due_at` | |

### ตาราง `notification_deliveries`

บันทึก channel / status / latency ต่อ event — `notify_event` + `GET /events/{id}/notification-deliveries`

> **หมายเหตุ:** `events` เป็น partitioned table (PK `(id, created_at)`) — `notification_deliveries.event_id` เป็น logical link **ไม่มี FK** (แบบเดียวกับ `event_feedback`)

---

## P5 — Governance (`028`)

| ตาราง | ใช้เมื่อ |
|-------|----------|
| `roles` + `role_permissions` + `user_role_assignments` | RBAC ราย tenant (seed จาก legacy `User.role`) |
| `sso_providers` | OIDC/SAML config ต่อ company |
| `data_export_jobs` | GDPR export queue |
| `saved_views` | filter presets (`/enterprise/saved-views`) |
| `worker_nodes` | fleet registry (`/enterprise/worker-nodes` sync Redis) |
| `audit_logs.request_id` + `before_state` / `after_state` | compliance |

**API prefix:** `/api/v1/enterprise/*`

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
cd backend && python -m scripts.backfill_rbac
cd backend && pytest tests/test_enterprise_quotas.py tests/test_enterprise_p3_p5.py tests/test_stream_url_auth.py tests/test_enterprise_export_sso.py tests/test_enterprise_rbac_auth.py tests/test_users.py -q
```

- [x] Backfill `pipelines.company_id` ครบ (migration 025)
- [x] Stream credentials merge เข้า pipeline / ping / preview (API wiring)
- [x] Superadmin ตั้ง `max_pipelines` ทดสอบ create เกินโควต้า → 400
- [x] Start pipeline → มีแถวใน `pipeline_run_log`
- [x] Worker error → `pipelines.last_error_message` อัปเดต

## Post-migration wiring (ไม่ต้อง Alembic ใหม่)

| รายการ | สถานะ |
|--------|--------|
| `stream_credentials` → pipeline start / ping / preview | ✅ |
| `notification_deliveries` จาก `notify_event` | ✅ |
| RBAC seed ตอนสร้าง company | ✅ |
| `data_export_jobs` background worker (`ENABLE_DATA_EXPORT_WORKER`, `/exports`) | ✅ |
| SSO login flow (`ENABLE_SSO_LOGIN`, discover/start/callback + SPA `/auth/sso-complete`) | ✅ |
| Auth ใช้ตาราง RBAC (`ENABLE_RBAC_AUTH`, **`require_permission`** → `user_role_assignments`) | ✅ |
| RBAC introspection API (`GET /enterprise/rbac/me`, `/rbac/roles`) + Settings UI | ✅ |
| Permission guards pilot (`cameras:write`, `settings:write` on export create) | ✅ |
| Permission guards rollout (pipelines, settings, events, users, locations, api-keys, enterprise admin) | ✅ |
| Permission guards Phase 8 (ai-models, ai-studio, worker, drift) + frontend ``RbacService`` | ✅ |
| Custom role CRUD + user role assignment UI | ✅ |
| User list แสดง ``assigned_role_code`` / ``assigned_role_name`` | ✅ |

---

## Auth & RBAC (post-migration Phases 6–10)

> Flag: **`ENABLE_RBAC_AUTH`** (default **`1`**) · exposed as **`rbac_auth`** ใน `GET /system/features` · backfill: `python -m scripts.backfill_rbac`

### Phase 6 — Introspection & permission guards (pilot)

| Endpoint / โมดูล | สิทธิ์ / หมายเหตุ |
|------------------|-------------------|
| `GET /enterprise/rbac/me` | ทุก user ที่ login แล้ว |
| `GET /enterprise/rbac/roles` | `settings:write` |
| `POST /cameras` (mutate) | `cameras:write` |
| `POST /enterprise/export-jobs` | `settings:write` |

Frontend: **Settings → Enterprise** แสดง roles/permissions ของ tenant + สิทธิ์ของ user ปัจจุบัน

### Phase 7 — Permission guards rollout

| โมดูล | Write / admin | Read |
|--------|---------------|------|
| `pipelines` | `pipelines:write` | `CurrentUser` (list/get) |
| `settings` | `settings:write` | — |
| `events` (bulk/handle/send-to-dataset) | `events:write` | feedback → `events:read` |
| `users` | `users:write` | `users:read` |
| `locations` | `cameras:write` | `CurrentUser` |
| `api-keys` | `settings:write` | — |
| `enterprise` (export, SSO, rbac/roles) | `settings:write` | saved-views → per **`page_key`**: `{events\|pipelines\|cameras}:read`; shared → `{page_key}:write` |
| `GET /enterprise/notification-deliveries` | `settings:read` | tenant delivery audit log (Settings → Delivery Logs) |

### Phase 8 — AI Studio / models + frontend RBAC

| โมดูล | Permission |
|--------|------------|
| `ai-models` GET | `models:read` |
| `ai-models` mutate / evaluate | `models:write` |
| `ai-studio` admin ops | `ai_studio:write` |
| `ai-studio` version list / import (user) | `ai_studio:read` |
| `worker/stats`, `reload-results` | `pipelines:read` |
| `worker/reload-models` | `models:write` |
| `drift-alerts` list | `pipelines:read` |
| `drift-alerts` ack/resolve | `pipelines:write` |

Frontend: ``RbacService`` (`GET /enterprise/rbac/me`), ``permissionGuard`` / ``companyAdminGuard``, Settings + sidebar nav กรองด้วย permissions

### Phase 9 — Custom role editing

| Endpoint | สิทธิ์ |
|----------|--------|
| `GET /enterprise/rbac/permissions` | `settings:write` |
| `POST /enterprise/rbac/roles` | `settings:write` |
| `PUT /enterprise/rbac/roles/{id}` | `settings:write` (custom only) |
| `DELETE /enterprise/rbac/roles/{id}` | `settings:write` (custom, unassigned) |
| `GET/PUT /enterprise/rbac/users/{id}/assignment` | `users:read` / `users:write` |

Frontend: **Settings → Enterprise** — สร้าง/แก้/ลบ custom role (`RbacRoleDialogComponent`) + **Users** dialog เลือก tenant role แล้ว assign

**ข้อจำกัด:** system roles (`superadmin`, `company_admin`, `user`) แก้/ลบไม่ได้ · custom permissions ต้องอยู่ใน `KNOWN_PERMISSIONS` (ไม่มี `*`) · ห้ามเปลี่ยน role ตัวเอง

### Phase 10 — User list role display

| ชั้น | รายละเอียด |
|------|------------|
| API | `UserResponse.assigned_role_code` + `assigned_role_name` — enrich ผ่าน `rbac_service.bulk_assigned_role_display()` + `user_service.enrich_user_responses()` |
| Endpoints | `GET/POST/PUT/DELETE /users`, superadmin `GET /superadmin/users` |
| UI | `/app/users`, `/superadmin/users` — chip แสดงชื่อ role (custom = cyan) · export Excel/PDF ใช้ชื่อที่ enrich แล้ว |

Legacy field ``users.role`` ยังอยู่สำหรับ JWT / backward compat — **UI ใช้ assigned fields เป็นหลัก**

### Phase 10b — JWT permission snapshot (post-migration)

| ชั้น | รายละเอียด |
|------|------------|
| Login / SSO | `create_access_token(..., assigned_role_code=..., permissions=[...])` จาก `rbac_service.jwt_permission_claims()` |
| Frontend | `TokenService.getPermissions()` · `RbacService.hasPermission()` ใช้ JWT ก่อน `/enterprise/rbac/me` |
| Tests | `test_login_jwt_includes_user_permissions`, `test_login_jwt_includes_assigned_role_code` |

**หมายเหตุ:** API authorization ยังอ่าน DB (`user_role_assignments`) — JWT เป็น snapshot สำหรับ UI; เปลี่ยน role ต้อง login ใหม่หรือ refresh `/rbac/me`

### Settings enterprise UI (post-schema)

| แท็บ Settings | API / i18n |
|---------------|------------|
| Enterprise | RBAC roles + permissions (`ENTERPRISE.*`) |
| Data exports | `GET/POST /enterprise/export-jobs` · `DATA_EXPORTS.*` · `SETTINGS.DATA_EXPORTS_TAB` |
| Delivery logs | `GET /enterprise/notification-deliveries` · `NOTIFICATION_LOGS.*` · `SETTINGS.DELIVERY_LOGS_TAB` |

### Permission catalog (custom roles)

| Permission | ใช้กับ (ตัวอย่าง) |
|------------|------------------|
| `cameras:read` / `cameras:write` | list/get vs create/update/delete cameras, locations write |
| `pipelines:read` / `pipelines:write` | list/start/stop vs CRUD pipeline |
| `events:read` / `events:write` | list vs bulk handle/delete/send-to-dataset |
| `users:read` / `users:write` | list users vs CRUD/face/role assignment |
| `settings:read` / `settings:write` | read settings vs notifications/API keys/enterprise |
| `models:read` / `models:write` | AI models list vs upload/evaluate |
| `ai_studio:read` / `ai_studio:write` | datasets/playground read vs train/admin |

## อ้างอิง

- [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md)
- `.cursor/rules/enterprise-platform.mdc`
- `.cursor/skills/enterprise-platform/SKILL.md`
