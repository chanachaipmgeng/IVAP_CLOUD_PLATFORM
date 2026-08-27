---
name: enterprise-platform
description: ทักษะสำหรับงาน Enterprise ของ IVAP — RBAC, audit, quotas, feature flags/overrides, integrations, migrations, idempotency, SSO, media storage
---
# Enterprise Platform Skill

Checklist ปฏิบัติเมื่อทำงานหมวด enterprise/multi-tenant อ้างอิงข้อตกลงเต็มที่ `.cursor/rules/enterprise-platform.mdc`

## 1. เพิ่ม endpoint ที่ต้องสิทธิ์ (RBAC)
- [ ] gate ด้วย `Depends(require_permission("resource:action"))` (ไม่ใช่เช็ค role ดิบ) — superadmin เท่านั้นใช้ `require_permission`-ข้าม หรือ `require_role("superadmin")`
- [ ] เพิ่ม permission ใหม่ลง seed/ตาราง `role_permissions` ให้ role ที่เกี่ยวข้องเห็น
- [ ] ฝั่ง FE gate ด้วย `RbacService.hasPermission(...)` / `permission.guard` ให้ตรงกัน
- [ ] scope ข้อมูลด้วย `resolve_tenant_company_id(user, company_id)` เสมอ
- [ ] query ตาราง tenant ใน `app/services/` ต้องมี `company_id` ใกล้เคียง — CI ตรวจด้วย `python scripts/check_tenant_company_id.py` (intentional PK lookup ใส่ `# noqa: company-id`)

## 2. Audit (ตาราง append-only)
- [ ] ทุก mutation ที่กระทบ tenant/security เรียก `audit_service.record(...)` (create/update/delete company, role, integration, api key, settings สำคัญ, **`user.update_self`** ที่ `PUT /users/me`)
- [ ] **ห้าม** update/delete `audit_logs` (trigger ใน migration 038 บังคับ append-only) — ถ้าต้อง "ลบ" ให้ใช้ flag/export แทน

## 3. Quotas & retention
- [ ] บังคับโควตา (cameras/pipelines/storage) ผ่าน `company_quota_service` ตอน "สร้าง" resource
- [ ] อ่านนโยบายเก็บข้อมูลผ่าน `get_effective_retention_days(db, company_id, kind=..., global_default=...)` (ค่าใน `CompanySetting.retention_policy`)
- [ ] งานลบจริงรันโดย **`app/services/retention_policy.py`** (API leader-gated ใน lifespan — ไม่ใช่ AI worker): 8 kinds ใน Settings UI + orphan sweep (`snapshots`/`clips`/`camera_previews` reuse `snapshots_days`, `floor_plans`, `camera_streams`, exports, playground); audit `retention.cleanup` ต่อ tenant — **datasets ไม่ age-delete**

## 4. Feature flag / per-tenant override
- [ ] **Canonical สำหรับ FE:** `GET /system/features` → `SystemFeaturesService` (รวม `ai_studio` / `face_recognition` / `training` / `sms_gateway` + flags infra อื่น)
- [ ] **Backend gate:** `FeatureFlagsService` / `require_flag` ใน `app/services/feature_flags.py` — ชื่อ env ต้องตรงกับ SystemFeatures
- [ ] flag ที่ให้ override ต่อ tenant ได้ ต้องเพิ่มใน whitelist **`OVERRIDABLE_FEATURE_KEYS`** (`endpoints/system_features.py`, bool-only) **และ** ปุ่ม tri-state ใน superadmin company dialog ให้ตรงกัน
- [ ] FE: `SystemFeaturesService.refresh()` หลัง login / `reset()` ตอน logout (อยู่ใน `AuthService` แล้ว)
- [ ] **SMS:** `SMSProvider` เป็น stub ที่ **fail-closed** จนกว่า `ENABLE_SMS_GATEWAY=1` + gateway จริง — ห้ามคืน success ปลอม

## 5. Media storage (primary blobs)
- [ ] เขียน media ผ่าน `get_media_storage().save(category, filename, bytes)` — **เก็บ stable path** `/prefix/filename` ใน DB
- [ ] ตอบ client ผ่าน `resolve_media_url(stored)` เมื่อ `MEDIA_STORAGE_BACKEND=s3` (presigned GET)
- [ ] ลบด้วย `delete_stored_media(url)` / `storage.delete(...)`
- [ ] **Phase 2 API แล้ว:** company_logos, user_avatars, tenant_sounds, floor_plans, camera_previews
- [ ] **ยัง local:** worker snapshots/clips — rewire แยก; ดู `docs/media-storage-s3.md`
- [ ] แยกจาก outbound `INTEGRATION_S3_*` (ส่ง media ออก webhook)

## 6. Integration adapter (outbound)
- [ ] mapping/payload ผ่าน `integration_mapper`; transport ใหม่เพิ่มใน `integration_transports` (HTTP/Kafka pattern เดิม)
- [ ] media ผ่าน `integration_media` (multipart/S3 presigned เมื่อ `ENABLE_INTEGRATION_S3_MEDIA`+bucket)
- [ ] webhook ต้องลงลายเซ็น **HMAC**; บันทึก delivery log + รองรับ retry

## 7. Migration (Alembic)
- [ ] เพิ่มไฟล์ใหม่ต่อท้าย head ปัจจุบัน (`045_face_embedding_ivfflat` — ตรวจ `ls backend/alembic/versions/` ก่อนเสมอ) — `down_revision` ชี้ head เดิม, **ห้ามแก้** migration ที่ apply แล้ว
- [ ] model ใหม่ใช้ mixins + `company_id` FK CASCADE + index (ดู `.cursor/rules/database-models.mdc`)
- [ ] **ตารางใหม่ที่มี `company_id` ต้องใส่ RLS policy** `ivap_tenant_isolation` + FORCE ใน migration ของตัวเอง — copy รูปแบบจาก `042_tenant_rls.py`
- [ ] Face ANN: `users.face_embedding` มี ivfflat (`vector_cosine_ops`) จาก `045` — อย่าสร้าง index ซ้ำ; rebuild `lists` เมื่อ enrollments ≫ 100k (`docs/perf-capacity-p2.md`)

## 8. Idempotency & SSO
- mutation สำคัญรองรับ `Idempotency-Key` (`middlewares/idempotency.py`) — retry ปลอดภัย
- SSO ที่ `sso_service.py` (flag `ENABLE_SSO_LOGIN`, OIDC discover/callback)

## 9. Auth hardening (2026-07)
- [ ] path ที่ตั้งรหัสผ่านใหม่ทุกจุด validate ผ่าน `app/core/password_policy.py` (field_validator ใน schema)
- [ ] disable user / เปลี่ยนรหัสผ่าน ต้องเรียก `token_revocation_service.revoke_all_for_user(redis, user_id)`
- [ ] refresh token = single-use (rotation + reuse detection); MFA (TOTP stdlib ใน `app/core/totp.py`) — endpoint `/auth/mfa/*`
- [ ] เหตุการณ์ auth สำคัญมี audit: `auth.logout`, `auth.account_locked`, `auth.refresh_reuse_detected`, `auth.mfa_enabled/disabled`
- [ ] ห้ามส่ง `Cache-Control` อื่นทับ `no-store` บน `/api/*` (APIHeadersMiddleware)

## Verify
เพิ่ม pytest ใน `backend/tests/` — รันจาก host ได้เลย (SQLite in-memory + FakeRedis); ใน container ใช้ dev override: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d` แล้ว `docker compose exec api pytest tests/`. ครอบคลุม happy path + auth (401/403) + tenant isolation — มี template ที่ `tests/test_cross_tenant_isolation.py` (generic JSON fingerprint walker)

CI ที่เกี่ยวกับ enterprise: `ruff` · `python scripts/check_tenant_company_id.py` · `pytest --cov-fail-under=55` · `promtool check rules prometheus/alert.rules.yml`
