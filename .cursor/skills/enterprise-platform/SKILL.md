---
name: enterprise-platform
description: ทักษะสำหรับงาน Enterprise ของ IVAP — RBAC, audit, quotas, feature flags/overrides, integrations, migrations, idempotency, SSO
---
# Enterprise Platform Skill

Checklist ปฏิบัติเมื่อทำงานหมวด enterprise/multi-tenant อ้างอิงข้อตกลงเต็มที่ `.cursor/rules/enterprise-platform.mdc`

## 1. เพิ่ม endpoint ที่ต้องสิทธิ์ (RBAC)
- [ ] gate ด้วย `Depends(require_permission("resource:action"))` (ไม่ใช่เช็ค role ดิบ) — superadmin เท่านั้นใช้ `require_permission`-ข้าม หรือ `require_role("superadmin")`
- [ ] เพิ่ม permission ใหม่ลง seed/ตาราง `role_permissions` ให้ role ที่เกี่ยวข้องเห็น
- [ ] ฝั่ง FE gate ด้วย `RbacService.hasPermission(...)` / `permission.guard` ให้ตรงกัน
- [ ] scope ข้อมูลด้วย `resolve_tenant_company_id(user, company_id)` เสมอ

## 2. Audit (ตาราง append-only)
- [ ] ทุก mutation ที่กระทบ tenant/security เรียก `audit_service.record(...)` (create/update/delete company, role, integration, api key, settings สำคัญ, **`user.update_self`** ที่ `PUT /users/me`)
- [ ] **ห้าม** update/delete `audit_logs` (trigger ใน migration 038 บังคับ append-only) — ถ้าต้อง "ลบ" ให้ใช้ flag/export แทน

## 3. Quotas & retention
- [ ] บังคับโควตา (cameras/pipelines/storage) ผ่าน `company_quota_service` ตอน "สร้าง" resource
- [ ] อ่านนโยบายเก็บข้อมูลผ่าน `get_effective_retention_days(db, company_id, kind=..., global_default=...)` (ค่าใน `CompanySetting.retention_policy`)
- [ ] งานลบจริงรันรายวันโดย `app/services/retention_cleanup.py` (leader-gated): ไฟล์ snapshot/clip ลบตาม `snapshots_days`/`clips_days`, แถว events ตาม `events_days`; env defaults `RETENTION_*_DAYS_DEFAULT` (0 = keep forever); ทุกการลบมี audit `retention.cleanup` — เพิ่มชนิดข้อมูลใหม่ให้ต่อในไฟล์นี้

## 4. Feature flag / per-tenant override
- [ ] flag deploy-level = env `ENABLE_*` → `/system/features`
- [ ] flag ที่ให้ override ต่อ tenant ได้ ต้องเพิ่มใน whitelist **`OVERRIDABLE_FEATURE_KEYS`** (`endpoints/system_features.py`, bool-only) **และ** ปุ่ม tri-state ใน superadmin company dialog ให้ตรงกัน
- [ ] FE: `SystemFeaturesService.refresh()` หลัง login / `reset()` ตอน logout (อยู่ใน `AuthService` แล้ว)

## 5. Integration adapter (outbound)
- [ ] mapping/payload ผ่าน `integration_mapper`; transport ใหม่เพิ่มใน `integration_transports` (HTTP/Kafka pattern เดิม)
- [ ] media ผ่าน `integration_media` (multipart/S3 presigned เมื่อ `ENABLE_INTEGRATION_S3_MEDIA`+bucket)
- [ ] webhook ต้องลงลายเซ็น **HMAC**; บันทึก delivery log + รองรับ retry

## 6. Migration (Alembic)
- [ ] เพิ่มไฟล์ใหม่ต่อท้าย head ปัจจุบัน (`042_tenant_rls` — ตรวจ `ls backend/alembic/versions/` ก่อนเสมอ) — `down_revision` ชี้ head เดิม, **ห้ามแก้** migration ที่ apply แล้ว
- [ ] model ใหม่ใช้ mixins + `company_id` FK CASCADE + index (ดู `.cursor/rules/database-models.mdc`)
- [ ] **ตารางใหม่ที่มี `company_id` ต้องใส่ RLS policy** `ivap_tenant_isolation` + FORCE ใน migration ของตัวเอง — copy รูปแบบจาก `042_tenant_rls.py` (migration 042 ครอบเฉพาะตารางที่มีอยู่ตอนรัน)

## 7. Idempotency & SSO
- mutation สำคัญรองรับ `Idempotency-Key` (`middlewares/idempotency.py`) — retry ปลอดภัย
- SSO ที่ `sso_service.py` (flag `ENABLE_SSO_LOGIN`, OIDC discover/callback)

## 8. Auth hardening (2026-07)
- [ ] path ที่ตั้งรหัสผ่านใหม่ทุกจุด validate ผ่าน `app/core/password_policy.py` (field_validator ใน schema)
- [ ] disable user / เปลี่ยนรหัสผ่าน ต้องเรียก `token_revocation_service.revoke_all_for_user(redis, user_id)`
- [ ] refresh token = single-use (rotation + reuse detection); MFA (TOTP stdlib ใน `app/core/totp.py`) — endpoint `/auth/mfa/*`
- [ ] เหตุการณ์ auth สำคัญมี audit: `auth.logout`, `auth.account_locked`, `auth.refresh_reuse_detected`, `auth.mfa_enabled/disabled`
- [ ] ห้ามส่ง `Cache-Control` อื่นทับ `no-store` บน `/api/*` (APIHeadersMiddleware)

## Verify
เพิ่ม pytest ใน `backend/tests/` — รันจาก host ได้เลย (SQLite in-memory + FakeRedis); ใน container ใช้ dev override: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d` แล้ว `docker compose exec api pytest tests/`. ครอบคลุม happy path + auth (401/403) + tenant isolation — มี template ที่ `tests/test_cross_tenant_isolation.py` (generic JSON fingerprint walker)
