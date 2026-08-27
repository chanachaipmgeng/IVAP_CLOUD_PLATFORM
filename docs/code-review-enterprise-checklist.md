# รีวิวโค้ดโปรเจ็ค IVAP — คู่มือเช็คลิสต์สู่มาตรฐาน Enterprise

> จัดทำ: 17 ก.ค. 2026 · ขอบเขต: Backend (FastAPI), AI Worker, Frontend (Angular 21/Nx), Infra (Docker/Helm), CI/CD, เอกสาร
> วิธีอ่าน: แต่ละหมวดมี **จุดแข็ง / จุดอ่อน / เช็คลิสต์ปรับปรุง** — เช็คลิสต์เรียงตามความสำคัญ, `[ ]` = ยังไม่ทำ, ระดับ **P0** = ควรทำก่อน go-live ลูกค้า enterprise, **P1** = ควรทำใน 1–2 เดือน, **P2** = ระยะยาว

## สรุปภาพรวม (Executive Summary)

| ด้าน | คะแนน | หมายเหตุ (อัปเดต 2026-08-02) |
|---|---|---|
| สถาปัตยกรรม & Layering | ★★★★★ | แยกชั้นชัดเจน, รองรับ horizontal scale (leader-lock), read-your-writes การันตีที่ middleware |
| Security | ★★★★★ | token revocation/rotation, JWT signing-key rotation (`kid`), MFA (TOTP + บังคับตาม role), lockout, password policy, RLS, no-store — ครบระดับ enterprise |
| Multi-tenancy | ★★★★★ | ชั้นแอป (resolve_tenant + test suite 14 ข้อ) + RLS ชั้น DB (migration 042, non-superuser runtime role) |
| Database | ★★★★★ | Partitioning, pgvector, PgBouncer, RLS + restore drill ซ้อมจริงแล้ว (log ใน runbook) + retention job |
| Testing | ★★★★★ | Backend 537 tests (floor 54%), cross-tenant + retention + auto-resume + offboarding suites, E2E business flow + acknowledge; frontend Vitest 97 tests/18 ไฟล์ (3 SignalStore ครบ, coverage floor 47/43/45/49) |
| CI/CD & Git hygiene | ★★★★☆ | CI ครอบ DEV, Conventional Commits ใช้จริง, ESLint errors = 0 — เหลือ branch protection (GitHub UI) + CD pipeline |
| Observability & Ops | ★★★★★ | SLO เป็นลายลักษณ์อักษร + burn-rate alerts + Grafana SLO dashboard (ทุก query validate กับ Prometheus จริง) |
| เอกสาร | ★★★★★ | เอกสารไทย+อังกฤษ ~40 ฉบับ + PDPA package + SLO + RLS runbook |

**ภาพรวม: P0 ปิดครบและ P1 หลักเสร็จแล้ว (ดูหมวด 12)** — ช่องว่างที่เหลือแบ่งเป็น 2 กลุ่ม: (ก) งานวิศวกรรม P1/P2 ที่ทำต่อได้ (deprecation policy, CD, migration testing) และ (ข) dependency ภายนอกที่ทีมโค้ดปิดเองไม่ได้ — **counsel sign-off เอกสาร PDPA** และ **branch protection บน GitHub UI**

---

## 1. สถาปัตยกรรมระบบ

### จุดแข็ง
- แยกชั้น `endpoints → services → models/schemas → core` เคร่งครัด; endpoint ไม่มี business logic, service ไม่ commit เอง (`get_db()` เป็นเจ้าของ transaction) — เป็น pattern ที่ถูกต้องและบังคับใช้จริง
- ออกแบบรองรับ horizontal scaling ตั้งแต่ต้น: งาน singleton (partition maintenance, MV refresh, health monitor) ถูก gate ด้วย Redis leader-lock (`main.py:86-100`) — ส่วนใหญ่ของระบบที่เขียนแบบนี้คือระดับ enterprise แล้ว
- Middleware stack ครบ: RequestID → StructuredLogging → APIHeaders → Idempotency → SecurityHeaders → SlowAPI rate limit — ลำดับถูกต้อง
- Feature flags 2 ระดับ (deploy-level env + per-tenant JSONB override พร้อม whitelist) — ยืดหยุ่นและปลอดภัย
- Optional services (Kafka, ClickHouse, Triton, MediaMTX) เป็น opt-in ทั้งหมด — ระบบหลักไม่พึ่งพา

### จุดอ่อน
- `lifespan` เป็นแบบ fail-soft: ถ้า Redis ล่มตอน start จะ log warning แล้วสตาร์ท background consumer ต่อด้วย client ที่ตายแล้ว (`main.py:55-63`) — `/readyz` จับได้ แต่ตัว consumer task อาจ crash-loop เงียบ ๆ
- Media files เสิร์ฟผ่าน FastAPI `StaticFiles` (10 mounts ใน `main.py`) — nginx proxy-cache ช่วยไว้ แต่ที่สเกลใหญ่ควรย้ายไป object storage
- `main.py` `create_app()` เริ่มยาว — mounts + probes + middleware รวมกัน

### เช็คลิสต์
- [x] **P1** — ✅ ส.ค. 2569: Background consumer มี retry/backoff + metric `ai_vision_consumer_restarts_total{consumer}` เมื่อ Redis หลุดตอน start หรือ consumer ล้ม (`event_consumer._run_supervised_consumer`)
- [x] **P1** — ✅ 2026-07-22: **ADR set** ใน `docs/adr/` (README + index) — 0001 rate limiting (slowapi+Redis ไม่ใช่ nginx/gateway), 0002 leader-locked singletons (ไม่ใช่ Celery beat), 0003 pgvector (ไม่ใช่ vector DB แยก), 0004 Postgres RLS tenant isolation, 0005 media storage abstraction; รูปแบบ Context→Decision→Consequences→Alternatives
- [x] **P2** (foundation) — ✅ 2026-07-22: **Media→S3 abstraction + tooling + แผน** — `app/services/media_storage.py` (`MediaStorage`: local disk เดิม | S3 presigned URL, เลือกด้วย `MEDIA_STORAGE_BACKEND`), `scripts/migrate_media_to_s3.py` (bulk copy local→S3, dry-run + `--confirm`, idempotent ไม่ลบ local), MinIO ใน compose (`--profile media-s3` + bucket init), runbook แผน phased `docs/media-storage-s3.md`. **พิสูจน์จริงบน MinIO**: save→presigned URL→fetch (bytes ตรง)→delete→404; migrate dry-run เห็น 22 ไฟล์/3.6MB map key ถูก; 8 unit ใหม่ (573 รวม). **Phase 2 (API categories ✅ ส.ค. 69)**: logo/avatar/sounds/floor plans/camera previews ผ่าน `get_media_storage()` + stable DB path / `resolve_media_url`. **Phase 2b (worker ✅ ส.ค. 69)**: snapshots/clips + thumbs ผ่าน `worker/worker_media.py`; events/notifications/integrations `resolve_media_url`
- [ ] **P2** — แยก mounts/probes ออกจาก `create_app()` เป็นโมดูลย่อย

---

## 2. Backend (FastAPI)

### จุดแข็ง
- Exception hierarchy กลาง (`app/core/exceptions.py`) + `register_exception_handlers` — ไม่มี `HTTPException` กระจัดกระจาย
- Idempotency middleware สำหรับ mutation, webhook มี HMAC signature, audit log เป็น append-only ด้วย DB trigger — สามอย่างนี้คือ checklist ของ enterprise integration ที่ทีมส่วนใหญ่ไม่มี
- Config รองรับ Docker secrets (`*_FILE`), `ENVIRONMENT=production` มี fail-fast validation, ปิด `/docs` + OpenAPI ใน production
- Type hints เต็มรูปแบบ + ruff เป็น CI gate
- Quota enforcement (`company_quota_service`) ณ จุดสร้าง resource

### จุดอ่อน
- Service layer 65 ไฟล์ — บางไฟล์น่าจะโตเกิน ควรมีเกณฑ์แตกไฟล์/โดเมน
- ยังไม่มี API versioning ที่ใช้งานจริงนอกจาก prefix `/api/v1` (มี `docs/api-versioning.md` แล้ว แต่ต้องยืนยันว่ามี deprecation policy)

### เช็คลิสต์
- [ ] **P1** — กำหนด API deprecation policy เป็นลายลักษณ์อักษร (header `Sunset`/`Deprecation`, ระยะเวลาแจ้งล่วงหน้า) — *ยังเปิด* (รอบนี้โฟกัส S3/lint/flags)
- [x] **P1** — ✅ 2026-07-22: **Upload validation กลาง** (`app/utils/upload_validation.py`) — ตรวจ **magic-byte** (ไม่เชื่อ client content-type) + **size cap** ต่อหมวด (image 10MB / audio 5MB / video 512MB, ตั้งผ่าน env) อ่านแบบ chunked ปฏิเสธก่อนโหลดทั้งไฟล์เข้า RAM; **SVG/polyglot ถูกปฏิเสธโดยธรรมชาติ** (ไม่มี magic raster → กัน stored-XSS จาก media mount) ใช้กับทุก endpoint ที่รับไฟล์: logo, sound, floor plan, avatar×2, face, camera preview/stream(VOD), model weight×2, playground image/video, dataset zip/import — 15 unit ใหม่ (565 รวม). **พิสูจน์จริงบน docker**: real PNG→200, SVG-as-PNG→400, SVG-as-MP3→400, 11MB PNG (cap 10)→400
- [x] **P2** — ✅ 2026-07-22: **Contract tests (schemathesis)** — `tests/test_contract_schemathesis.py` fuzz OpenAPI schema ยิง GET collection endpoints ตรวจ `not_a_server_error` (ไม่มี 5xx บน fuzzed query params) + seed superadmin token ต่อ case; marker `contract` แยกจาก main run (in-process + lifespan จริง จึงช้า) รันเป็น CI step เฉพาะ; pin `schemathesis<4` (4.x ต้อง pytest 9 ชน pytest-asyncio) + workaround OpenAPI 3.1→3.0.3. **ระหว่างทางจับบั๊กจริง**: lifespan shutdown เรียก `redis.aclose()` ที่ไม่มีใน redis-py 4.x → ทุก request 500 (เห็นใน docker shutdown log ด้วย) — แก้เป็น aclose/close version-agnostic. พิสูจน์: 5 passed หลังแก้ + suite เต็ม 565 ไม่กระทบ
- [ ] **P2** — ตั้งเพดานขนาดไฟล์ service (เช่น 500 บรรทัด) เป็น convention ใน CLAUDE.md

---

## 3. Security & Authentication

### จุดแข็ง
- bcrypt สำหรับรหัสผ่าน, JWT แยก `typ` access/refresh, RBAC ด้วย `require_permission("resource:action")`
- Security headers middleware + CSP, rate limiting เก็บ state ใน Redis (ไม่หายเมื่อ restart)
- CI มี pip-audit, npm audit, gitleaks, Trivy — supply-chain scanning ครบชุดพื้นฐาน
- SSO (OIDC) มีแล้วแบบ flag, audit ทุก mutation ที่กระทบ tenant/security

### จุดอ่อน — **หมวดนี้เคยมีช่องโหว่เชิงตรรกะ (ปิดแล้ว ส.ค. 2569)**

> รายการด้านล่างเป็น**ประวัติปัญหาที่พบตอนรีวิว** — แก้ครบแล้วตามเช็คลิสต์ด้านล่างและหมวด 12  
> อย่าใช้ย่อหน้านี้เป็น backlog เปิด; ดูข้อที่ยัง `[ ]` เท่านั้น

- ~~**`decode_access_token` ยอมรับ token ที่ไม่มี claim `typ`**~~ → บังคับ `typ == "access"` แล้ว
- ~~**ไม่มี token revocation**~~ → `jti` + Redis denylist + refresh rotation + logout
- ~~ไม่เห็นกลไก refresh token rotation~~ → single-use + reuse detection
- ~~HS256 กุญแจเดี่ยว~~ → keyring `kid` + `JWT_SIGNING_KEYS` / `JWT_ACTIVE_KID`
- ~~ยังไม่มี MFA/2FA~~ → TOTP + enforcement ตาม role + UI

### เช็คลิสต์
- [x] **P0** — ✅ 2026-07-17: บังคับ `typ == "access"` เข้มงวดแล้ว (`security.py`)
- [x] **P0** — ✅ 2026-07-17: เพิ่ม `jti`+`iat` ในทุก token, Redis denylist (`token_revocation_service.py`), refresh rotation แบบ single-use + reuse detection (revoke ทุก session + audit), endpoint `POST /auth/logout`, revoke-all เมื่อเปลี่ยนรหัสผ่าน/deactivate user — ครอบทั้ง REST และ WebSocket
- [x] **P0** — ✅ 2026-07-17: Account lockout (5 ครั้ง/15 นาที → ล็อก 15 นาที, ปรับได้ผ่าน `LOGIN_MAX_FAILED_ATTEMPTS` ฯลฯ) + audit event `auth.account_locked`
- [x] **P1** — ✅ 2026-07-17: MFA (TOTP, stdlib ไม่เพิ่ม dependency) — `/auth/mfa/setup|enable|disable`, login บังคับ `otp_code` เมื่อเปิดใช้, migration 041, audit events + **UI ครบ** (ช่อง OTP ตอน login, การ์ด MFA ในหน้าโปรไฟล์) ทดสอบ E2E กับ stack จริงผ่านทั้งวงจร — ✅ 2026-07-22: **นโยบายบังคับ + QR ครบ**: `MFA_REQUIRED_ROLES` (platform floor) ∪ `company_settings.security_policy` (tenant เพิ่มได้ ลดต่ำกว่า floor ไม่ได้, migration 043) → ตัดสินตอนออก token แล้วประทับเป็น claim `mfa_pending` (ไม่มี query ต่อ request) → `get_current_user` ตอบ 403 `MFA_ENROLLMENT_REQUIRED` ทุก path ยกเว้น allowlist สำหรับ enroll (`/auth/refresh` เปิดไว้ ให้แลก token ใหม่หลัง enroll เสร็จ), ผู้ใช้ที่ถูกบังคับ self-disable ไม่ได้, audit `settings.security_policy_updated`; QR เรนเดอร์ฝั่ง server เป็น inline SVG (`segno`) — otpauth URL จึงไม่กลายเป็น GET ที่แคชได้; UI: banner + QR ในหน้าโปรไฟล์ (auto-open setup, refresh token อัตโนมัติหลัง enroll) + ตารางเลือกบทบาทใน Settings → Security (บทบาทตาม floor ล็อกไว้) — **พิสูจน์จริงบน docker**: 14 unit ใหม่ (522 รวม) + live login→403→enroll→ปลดล็อก→disable ถูกปฏิเสธ + UI ตรวจผ่านเบราว์เซอร์ (QR 285px, redirect กลับหน้า enroll, claim หายหลัง enroll)
- [x] **P1** — ✅ 2026-07-22: **key rotation ด้วย `kid`** — keyring (`app/core/jwt_keys.py`): ทุก token แนบ `kid` ใน header, `JWT_SIGNING_KEYS` (JSON `{kid: secret}`) + `JWT_ACTIVE_KID` เลือกคีย์เซ็น, `SECRET_KEY` อยู่ใต้ kid `default` เสมอ (โทเคน legacy ที่ไม่มี kid verify ผ่านตัวนี้). หมุนได้โดยไม่ logout: เพิ่มคีย์ใหม่คงคีย์เก่า → เปลี่ยน active kid → รอ 1 ช่วงอายุ refresh → ลบคีย์เก่า. Production ตรวจความยาวคีย์ (≥32) + active kid resolve ได้ตอน startup. **พิสูจน์จริงบน docker**: 10 unit ใหม่ (532 รวม) + live sign(k1)→rotate(k2 คง k1: โทเคนเก่ายัง 200)→drop k1(โทเคนเก่า 401)→คืน default(kid=default). runbook ใน `docs/ความปลอดภัยและการปฏิบัติการ.md §5.1`
- [x] **P1** — ✅ 2026-07-17: Password policy ตาม NIST 800-63B (`app/core/password_policy.py` — length + common-password blocklist บังคับที่ schema ทุก path ตั้งรหัสใหม่) — ขยาย list เป็น HIBP top-10k ได้ภายหลัง
- [ ] **P2** — Penetration test ภายนอกอย่างน้อยปีละครั้ง + เก็บรายงานไว้ตอบ security questionnaire
- [ ] **P2** — ทำ SOC 2 / ISO 27001 gap analysis (audit log ที่ append-only + เอกสาร ops ที่มีอยู่ทำให้เริ่มได้ไม่ยาก)

---

## 4. Multi-tenancy (ความเสี่ยงสูงสุดของระบบ)

### จุดแข็ง
- ทุกตารางมี `company_id` FK CASCADE, มี helper กลาง `resolve_tenant_company_id()` แยก superadmin/tenant ชัดเจน
- Per-tenant feature overrides ผ่าน whitelist (bool-only) — ปิดช่อง privilege escalation ทาง flag

### จุดอ่อน
- **Isolation อยู่ที่ชั้นแอปพลิเคชันชั้นเดียว** — query ใดที่ลืม filter `company_id` = ข้อมูลข้ามบริษัทรั่วทันที ด้วย 65 service files ความน่าจะเป็นที่จะพลาดสักจุดเมื่อระบบโตขึ้นไม่ใช่ศูนย์ และเป็น incident ประเภทที่ทำลายความเชื่อมั่น SaaS ได้ในครั้งเดียว

### เช็คลิสต์
- [x] **P0** — ✅ 2026-07-17: cross-tenant leakage test suite (`tests/test_cross_tenant_isolation.py`, 14 tests) — 2 บริษัท, generic JSON-walker ตรวจทุก field, ครอบ list 6 endpoints + get-by-id + `?company_id=` ของบริษัทอื่น — ผ่านทั้งหมด (isolation ปัจจุบันแน่นหนา)
- [x] **P1** — ✅ 2026-07-19: PostgreSQL RLS (migration 042) — policy `ivap_tenant_isolation` บน 27 ตาราง + FORCE, tenant GUC ผูกใน `get_current_user` แบบ transaction-local (ปลอดภัยกับ PgBouncer transaction pooling), runtime role `ivap_app` non-superuser (สร้างโดย `deploy/postgres-init/`; migrations ยังใช้ owner) — **พิสูจน์กับ stack จริง**: tenant เห็นเฉพาะของตน, insert ข้าม tenant โดน DB ปฏิเสธ, worker/API/smoke ปกติ — รายละเอียด docs/ความปลอดภัยและการปฏิบัติการ.md § RLS (production ต้องใช้ non-superuser role เท่านั้น)
- [x] **P1** — Lint/CI guard: `backend/scripts/check_tenant_company_id.py` + CI step (heuristic + `# noqa: company-id`)
- [ ] **P2** — เอกสาร tenant data lifecycle: การลบบริษัท → ลบข้อมูลครบภายในกี่วัน, media files บนดิสก์ถูกลบด้วยหรือไม่ (FK CASCADE ไม่ครอบคลุมไฟล์)

---

## 5. Database

### จุดแข็ง
- `events` partition รายเดือน + materialized view สำหรับ heatmap — ออกแบบเพื่อปริมาณข้อมูลจริง
- pgvector + ivfflat สำหรับ face embeddings, PgBouncer หน้าฐานข้อมูล, Alembic 43 migrations เรียงเลขมีวินัย
- Audit table มี DB trigger กัน UPDATE/DELETE — integrity บังคับที่ชั้นฐานข้อมูล ไม่ใช่แค่โค้ด

### จุดอ่อน
- **HA และ Backup ยังเป็นเอกสาร** (`docs/postgres-ha-และ-backup.md`) — ยังไม่เห็นหลักฐานว่ามี automated backup ที่ทำงานจริง และไม่เคยซ้อม restore
- Retention policy ของ events/snapshots/clips ควรผูกกับ quota และสัญญาลูกค้าอย่างชัดเจน

### เช็คลิสต์
- [x] **P0** (บางส่วน) — ✅ 2026-07-17: ซ้อม restore จริงผ่านแล้ว (`scripts/backup-restore-drill.sh` — non-destructive, dump 1s/restore 3s, 56 ตาราง row counts ตรงหมด, บันทึกใน runbook) — **ยังเหลือ**: ตั้ง cron backup อัตโนมัติบน production + drill กับข้อมูลขนาดจริง
- [ ] **P1** — PITR (WAL archiving) สำหรับ production
- [x] **P1** — ✅ 2026-07-19: retention ต่อ tenant + งานลบอัตโนมัติ; ✅ 2026-07-20 **consolidated**: พบว่า `retention_cleanup.py` (task #14) ซ้ำซ้อนกับ `worker/retention_policy.py` ที่ enforce ครบ 8 ประเภทอยู่แล้ว — รวมเป็น `app/services/retention_policy.py` ตัวเดียว (leader-gated ใน API, exactly-once, ย้ายออกจาก worker), ครบ 8 ประเภท (events/recordings/snapshots/clips/playground/exports/camera_streams/floor_plans + orphan sweep รวม camera_previews reuse snapshots_days) + audit `retention.cleanup` ต่อ tenant, **UI ครบใน `/app/settings/retention`** — พิสูจน์: 507 unit + live pass ใน API + E2E round-trip; ✅ 2026-07-22: **offboarding script เสร็จ** — `scripts/offboard_tenant_media.py` + `tenant_offboarding_service.py` ลบ media ทั้ง tenant ครบทุกหมวด (snapshots/clips/recordings/camera_previews/camera_streams/floor_plans/logo/tenant_sounds/avatars/exports), dry-run เป็นค่าเริ่มต้น + `--confirm <slug>` กันลบผิด, audit `tenant.media_purged`, media-only (audit_logs append-only ทำให้ลบแถว companies แยกต่างหาก). **พิสูจน์จริงบน docker**: 5 unit ใหม่ (537 รวม) + dry-run/real delete บน disposable tenant (ไฟล์+subtree หาย, audit เขียน, Acme 23 ไฟล์ไม่ถูกแตะ)
- [x] **P2** — ✅ 2026-07-22: **Migration testing ใน CI** (job `migrations` ใน `ci.yml`) — บน Postgres เปล่า (pgvector image): `alembic upgrade head` จากฐานเปล่า (blocking) + `downgrade -1` แล้ว re-upgrade (blocking — pytest รันบน SQLite จึงไม่เคยทดสอบ chain จริงบน PG) + `alembic check` drift (advisory เพราะ partition `events_*` runtime ทำให้ autogenerate เห็น phantom index). **พิสูจน์จริง**: รันทั้ง 3 คำสั่งบน throwaway DB ผ่าน (upgrade→043, downgrade/upgrade exit 0)
- [x] **P2** — ✅ 2026-07-22: ทดสอบ downgrade path ของ migration ล่าสุด — อัตโนมัติใน CI job `migrations` ข้างต้น (`downgrade -1` + re-upgrade ทุกรอบ)

---

## 6. AI Worker

### จุดแข็ง
- Adapter pattern (`yolo_detection_adapter`, `insightface_adapter`, `custom_logic_adapter`) — เพิ่ม model ใหม่ไม่แตะ pipeline หลัก
- วินัย async ดี: inference/JPEG/image ops ผ่าน `asyncio.to_thread` ทั้งหมด — ไม่ block event loop
- Control ผ่าน Redis pubsub, 1 pipeline = 1 runner — แยก failure domain ชัด
- รองรับทั้ง local inference และ Triton, hardware decode เป็น flag

### จุดอ่อน
- Worker เป็น stateful long-running process — ต้องมั่นใจเรื่อง crash recovery: ถ้า worker ตาย pipeline ที่วิ่งอยู่ resume เองหรือไม่
- GPU resource management: quota นับจำนวน pipeline + **VRAM admission** (`VRAM_ADMISSION_MIN_MB`, worker heartbeat `cuda_free_mb`) — 0 = ปิด (fail-open)

### เช็คลิสต์
- [x] **P1** — ✅ 2026-07-19: Pipeline auto-resume — health monitor (leader-gated ใน API) reconcile ทุก 10s: pipeline ที่ DB บอก running แต่ worker heartbeat หาย + พ้น grace 120s → re-enqueue start task (payload builder เดียวกับ start ปกติ), เกิน 3 ครั้ง/10 นาที → ตั้งสถานะ error + run log `auto_resume_giveup` (กัน restart loop) — env: `ENABLE_PIPELINE_AUTO_RESUME`, `PIPELINE_RESUME_GRACE_SECONDS` ฯลฯ + **per-pipeline metrics ต่อสายจริงแล้ว**: `ai_vision_pipeline_fps`/`ai_vision_pipeline_frames_total{stage=read|ai}` (เดิมประกาศแต่ไม่เคย set) + `ai_vision_pipeline_auto_resume_total` ฝั่ง API — พิสูจน์จริง: worker restart → pipeline กลับมาเอง, unit 4 ข้อ
- [x] **P1** — ✅ 2026-08-02: **Per-pipeline health metrics + alert ครบ** — metric per-pipeline (fps จริง, frames per-stage read/ai, reconnects) wire ใน heartbeat อยู่แล้ว; เพิ่ม **recording rules** `pipeline:frame_drop_ratio:5m` (= 1 − ai/read, สัญญาณ worker ตามไม่ทัน คนละเคสกับ low-fps) + `pipeline:inference_latency:p95_5m` + read/ai fps, และ **alert** `PipelineFrameDropHigh` (drop>50% while reading, 10m) + `InferenceLatencyHigh` (p95>1s, 10m) — ร่วมกับ `PipelineLowFps`/`PipelineReconnectStorm`/`InferenceWorkerDown` ที่มีอยู่. **พิสูจน์จริง**: `promtool check rules` = 28 rules OK, PromQL ทั้ง 3 parse บน Prometheus จริง, SIGHUP reload → 6 rules health=ok; + Grafana panel FPS read-vs-ai + drop-ratio (ai-inference.json)
- [x] **P2** — ✅ ส.ค. 69: VRAM-aware admission — `assert_vram_allows_start` ใน `start_pipeline`; worker heartbeat ใส่ `cuda_free_mb`/`cuda_total_mb`; ตั้ง `VRAM_ADMISSION_MIN_MB` (เช่น 512) บน GPU deploy — 0 = ปิด / fail-open เมื่อไม่มี CUDA heartbeat
- [ ] **P2** — Chaos test: ดึง RTSP หลุดกลางคัน, Redis restart, ตรวจว่า pipeline ฟื้นเองใน N วินาที

---

## 7. Frontend (Angular 21 / Nx)

### จุดแข็ง
- Stack ทันสมัยและมีวินัย: standalone components, Signals, zoneless, NgRx SignalStore — ไม่มี legacy pattern ปน
- i18n เป็น CI gate (en/th key parity + ตรวจ raw key) — สองภาษาไม่หลุด sync แน่นอน
- Path alias บังคับด้วย ESLint กัน cross-feature import มั่ว, Material 3 มี convention กลาง (`ivap-m3-native`, `IvapFormFieldDirective`)
- Playwright E2E + render-smoke ต่อ production nginx image ใน CI
- ✅ 2026-08-02: **ธีม "Command HUD"** (graphite + safety-amber, flat/hairline/คมชัด, ไม่มี glass/glow) — token-driven ทั้งหมด (`styles.scss`, `tokens.scss`, `material-theme.scss`, `brand-motion.scss`) เปลี่ยนธีมที่ token ไม่แตะ component; verify สดทั้ง dark+light (dashboard/login/landing/events) + การ์ด landing เป็นกราไฟต์เข้มทั้ง 4 section

### จุดอ่อน
- ~~**Unit test บาง**: 14 spec files~~ → 18 spec files/97 tests, store หลักครบ (2026-07-22); component logic ยังเพิ่มได้อีก
- **ESLint baseline ~536 warnings** ถูก downgrade เป็น warn — เป็น ratchet ที่ดี แต่ถ้าไม่มีแผน burn-down จะค้างถาวร
- ~~E2E ครอบแค่ auth/cameras/dashboard/pipelines~~ → ครอบ business flow ครบวงจร + event acknowledge แล้ว (2026-07-21)

### เช็คลิสต์
- [x] **P1** — ✅ 2026-07-22: **store หลักครบทั้ง 3** — Vitest spec ให้ `AlarmStore` (pending count + live buffer cap 50 + latestEventTypes + markHandled), `CompanyStore` (cache-fresh gating + upsert/remove + currentCompany), `PipelineStore` (running/byId/healthyCount computed + refreshHealth merge/error + remove ล้าง health) รวม +25 tests (72→97, 18 ไฟล์) เทสต์ตาม logic (success/error branches, cache TTL, clamp) ไม่ใช่ไล่ %; ratchet coverage floor 40/38/30/40 → 47/43/45/49 (baseline จริง ~49% stmts / 51% lines) + ครอบ `token.service.isMfaEnrollmentPending`
- [x] **P1** — ✅ 2026-07-17: ล้าง ESLint **errors เหลือ 0** (module boundary + `CROSS_FEATURE_DEBT` 11 รายการ); ✅ 2026-07-20: **burn-down warnings 176→82** + โปรโมต 6 rules เป็น error (`no-unused-vars` พร้อม `^_` patterns, `no-empty-function`, `no-empty-lifecycle-method`, `prefer-inject`, `template/prefer-control-flow`, `template/eqeqeq` + allowNullOrUndefined) — แปลง 5 shared components เป็น `@if/@switch` + E2E welcome-wizard คุ้มกัน — ✅ 2026-07-20: **CROSS_FEATURE_DEBT เคลียร์หมด** (ย้าย 11 components + closure ไป shared, 17 ไฟล์) และ ✅ **ESLint 0 errors / 0 warnings — ratchet ปิดสมบูรณ์**: typed ทุก `any` (27), rename outputs ที่ชน native events (9), แก้ a11y ครบ (dropzone/card ได้ keyboard+focus, scrim เป็น `<button>`, label หัวข้อเป็น `<span>`, img มี alt) — ทุก rule อยู่ที่ "error" โค้ดใหม่พังเกทตั้งแต่ commit แรก
- [x] **P1** — ✅ 2026-07-20: E2E business flow (`e2e/business-flow.spec.ts`): login → สร้างพื้นที่ → สร้างกล้อง (ผ่าน UI dialog, selector แบบ language-agnostic) → กล้องโผล่ใน pipeline wizard → ตาราง events + เปิด detail → ลบข้อมูลอัตโนมัติผ่าน API (unique run id) — ผ่าน 3/3 รอบ (~6s) และ**การทำ E2E นี้จับบั๊กจริง 2 ตัว**: (1) `cacheInterceptor` แคช GET 60s โดยไม่ invalidate ตอน mutation → สร้างอะไรก็ไม่ขึ้นจอจนกด reload — แก้เป็น auto-evict resource family + unit tests 4 ข้อ (2) backend commit หลังส่ง response (read-your-writes) + ไม่มี `Cache-Control` — เพิ่ม DbSessionMiddleware (commit ก่อนส่ง) + `no-store` บน /api — ✅ 2026-07-21: **ขยายถึง acknowledge alarm** (`e2e/events-acknowledge.spec.ts`): operator กด mark-handled จากตาราง events → ยืนยัน `PUT /events/{id}/handle` = 200 + `status: handled` แล้ว fetch ซ้ำพิสูจน์ว่า persist จริง (cleanup ผ่าน bulk-delete) — ระหว่างทางแก้โครงสร้าง suite: login ครั้งเดียวใน `auth.setup.ts` + `storageState` (เดิมทุก spec login เอง → ชน rate limit 429 13 ครั้งตอนรัน parallel), ผ่อน login limit 5→30/min พร้อมเหตุผล NAT (per-account lockout ยังคุมbrute force), และซ่อม spec เก่าที่ยัง assert ข้อความอังกฤษกับ UI ไทย (cameras/pipelines/preset) — **ผลรวม: 17 passed / 2 skipped, เขียวติดกัน 2 รอบ**
- [x] **P2** — Bundle size budget ใน `project.json` (initial warning 1800kB / error 5MB; prod build บังคับ)
- [x] **P2** — ✅ 2026-07-22: **Accessibility audit (WCAG AA)** login/dashboard/live — จับ+แก้ 2 บั๊กจริง: (1) `<html lang>` ไม่ตรงภาษาที่ render (UI ไทยแต่รายงาน `lang="en"` — ผิด 3.1.1) → `App` sync `document.documentElement.lang` ตอน boot + `onLangChange`, `index.html` default `lang="th"`; (2) `<h1>` ซ้ำทุกหน้า (ชื่อบริษัท/brand ใน nav เป็น h1 ควบกับ page-title — ผิด 1.3.1) → เปลี่ยน brand เป็น `<div>` ทั้ง tenant+superadmin layout. ที่เหลือสะอาด (label/ปุ่ม/alt ครบจากงาน a11y burn-down). **พิสูจน์จริงบน docker (prod image)**: login/dashboard/live → `lang=th` + h1 เดียว, สลับ en→`lang=en`; + Playwright `a11y-smoke.spec.ts` (4 tests) กัน regression

---

## 8. Testing โดยรวม

### จุดแข็ง
- Backend 471 test functions, รันกับ Postgres+Redis จริงใน CI (ไม่ mock DB) — คุณภาพ test สูงกว่า mock-everything มาก
- มี worker tests, E2E, k6 load test (ตาม roadmap phase C)

### จุดอ่อน
- Coverage gate 50% (จริง ~55%) — ต่ำกว่ามาตรฐาน enterprise ทั่วไป (70–80%)
- ไม่มี cross-tenant isolation test แบบเป็นระบบ (ดูหมวด 4)
- `backend/tests/` ไม่ mount เข้า api container — รัน test ใน container ต้อง `docker cp` ทีละไฟล์ (friction ทำให้คนเลี่ยงการรัน test)

### เช็คลิสต์
- [x] **P0** — ✅ 2026-07-17: Cross-tenant test suite (รายละเอียดหมวด 4)
- [x] **P1** — ✅ 2026-07-17: coverage floor 50→54 (baseline จริง 56%, 500 tests) — ratchet ต่อทุกไตรมาสจนถึง 75
- [x] **P1** — ✅ 2026-07-17: `docker-compose.dev.yml` mount `tests/`+`alembic/` เข้า api container (อัปเดต CLAUDE.md แล้ว)
- [ ] **P2** — Mutation testing (mutmut) กับโมดูล security + tenancy เพื่อวัดว่า test จับ bug ได้จริง

---

## 9. CI/CD & Git Hygiene

### จุดแข็ง
- CI gate ครบและ**เป็น blocking จริง**: ruff, pytest+coverage, i18n parity, ESLint, prod build, Vitest, render-smoke, helm lint, security scans — ครบกว่าทีม enterprise จำนวนมาก
- Nx affected ทำให้ lint เร็ว, มี artifact upload ของ coverage

### จุดอ่อน — **หมวดนี้เป็นจุดอ่อนเชิงวินัยที่ชัดที่สุด**
- **Commit message ไร้ความหมาย**: ประวัติล่าสุดคือ `audit`, `audit`, `w`, `event`, `s` — audit trail ของโค้ดใช้ไม่ได้เลย ย้อนหา "ทำไมถึงเปลี่ยน" ไม่ได้
- **Working tree มีไฟล์แก้ค้างจำนวนมาก** (หลายสิบไฟล์ข้ามหลาย feature) — เสี่ยง commit ก้อนยักษ์ที่ review ไม่ได้ และงานหายถ้าเครื่องมีปัญหา
- CI trigger กำหนด `branches: [main, develop]` แต่ branch ทำงานจริงคือ `DEV` — **ต้องตรวจว่า CI รันจริงบน branch นี้** ถ้าไม่ตรง แปลว่างานทั้งหมดตอนนี้ไม่ผ่าน CI เลย
- ไม่เห็น branch protection / บังคับ PR review (ทีมคนเดียวเข้าใจได้ แต่ควรตั้งไว้ก่อนทีมโต)

### เช็คลิสต์
- [x] **P0** — ✅ 2026-07-17: เพิ่ม `DEV` ใน CI trigger (push + pull_request) แล้ว
- [x] **P0** — ✅ 2026-07-19: working tree เคลียร์แล้ว (เจ้าของโค้ด commit `4162038 P0`); งานถัดจากนั้นทั้งหมด commit แบบ Conventional Commits แยกโดเมน
- [ ] **P1** — ใช้ Conventional Commits (`feat:`, `fix:`, `chore:` + scope) — เพิ่ม commitlint hook กันลืม
- [ ] **P1** — Branch protection บน main/DEV: บังคับ CI ผ่าน + ห้าม force-push
- [x] **P1** — ✅ 2026-07-22: **CD pipeline** (`.github/workflows/cd.yml`) — trigger หลัง CI ผ่านบน `main` (`workflow_run`) → build 3 images → tag ด้วย git SHA + `latest` → push GHCR → deploy-staging + smoke `/readyz` (opt-in ผ่าน `STAGING_DEPLOY_ENABLED`); ตรวจ YAML ผ่าน — runbook ใน `docs/การติดตั้งและดีพลอย.md §8.1`
- [x] **P2** — ✅ 2026-07-22: **SBOM + image signing** ใน `cd.yml` — syft สร้าง SBOM (SPDX JSON) ต่อ image → cosign เซ็นแบบ keyless (OIDC, `id-token: write`) + attest SBOM เข้ากับ image; วิธี `cosign verify` อยู่ใน deploy runbook §8.1
- [x] **P2** — ✅ 2026-07-22: **Dependabot** (`.github/dependabot.yml`) — version updates รายสัปดาห์ 5 ecosystem: pip (backend), npm (frontend), github-actions, docker (backend+frontend base images); group minor/patch เป็น PR เดียวต่อ ecosystem (major แยก), target `DEV` เพื่อผ่าน CI ก่อน, `chore(deps)` prefix + labels — YAML/schema validated (security update เป็น repo setting แยก)

---

## 10. Observability & Operations

### จุดแข็ง
- Probes แยก `/livez` (ไม่มี I/O) กับ `/readyz` (เช็ค DB+Redis คืน 503) — ถูกตำราเป๊ะ, มี `/health/detailed`
- Prometheus + Grafana + Loki, structured logging + request ID ทุก request, OTel tracing พร้อมเปิด
- Runbook ภาษาไทยสำหรับทีม support, Helm chart มีและ lint ใน CI

### จุดอ่อน
- ยังไม่มี **SLO/SLA ที่นิยามเป็นตัวเลข** (เช่น API p99 < 500ms, event delivery < 5s, uptime 99.9%) — alert ที่มีอยู่จะเป็น threshold ตามความรู้สึก ไม่ใช่ตาม error budget
- Alert routing/on-call: มี alerting แล้ว แต่ต้องชัดว่าใครรับ alert ตอนตีสาม และ escalate อย่างไร

### เช็คลิสต์
- [x] **P1** — ✅ 2026-07-17: SLO ประกาศแล้ว (`docs/slo.md`) + recording rules + multiwindow burn-rate alerts; ✅ 2026-07-19: **Grafana SLO dashboard** + แก้บั๊ก label `status_code`→`status="5xx"`; ✅ 2026-07-20: **event end-to-end latency metric** (`ai_vision_event_e2e_latency_seconds` — detection→delivery, live path only, DLQ กันออก) + SLO #4 (p95<5s) + recording rules `event:e2e_latency:p95/p99_5m` + alert `EventE2ELatencyHigh` + dashboard row — **พิสูจน์จริง**: unit 6 ข้อ + live (inject event 1.5s → observe 2.12s, bucket ถูกต้อง)
- [x] **P1** — ✅ 2026-07-22: **Incident response process** (`docs/incident-response.md`) — SEV1/2/3 (นิยาม + ack time + รอบ comms) ผูกกับ SLO alert, บทบาท IC/Ops/Comms, flow detect→declare→mitigate→resolve→postmortem, เครื่องมือกู้คืน (rollback SHA/โมเดล, restore.sh, feature flags, key rotation), แจ้งเหตุข้อมูล ≤72 ชม. ตาม DPA, เทมเพลต status update + **postmortem แบบ blameless**; cross-link จาก support runbook §6
- [ ] **P2** — Synthetic monitoring จากภายนอก (uptime check ยิง `/readyz` + login flow) — รู้ก่อนลูกค้าโทรมา
- [x] **P2** — ✅ 2026-07-22: **Log PII masking + retention** — `app/utils/log_scrub.py` ติดตั้ง LogRecordFactory ที่ scrub ทุก record (อีเมล→`***@domain`, JWT, bearer, `secret=` ใน query, + redact key อ่อนไหว recursive) ทำงานกับ formatter ใดก็ได้รวม uvicorn access log; ปิด SQL echo ที่ต้นทาง (`SQL_ECHO=0`, แยกจาก DEBUG) เพราะ echo log พารามิเตอร์ SQL ผ่าน `%r` ซึ่ง scrub ตอนสร้าง record ไม่ทัน; toggle `LOG_PII_MASKING`; Loki retention 7 วัน (documented). **พิสูจน์จริงบน docker**: 13 unit ใหม่ (550 รวม) + live login/sso ด้วยอีเมลไม่ซ้ำ → ไม่มี PII ดิบใน log, access line mask `***@acme.com`, toggle off→raw กลับมา (พิสูจน์ว่าเป็นโค้ดเราจริง), echo off→0 sqlalchemy param lines

---

## 11. เอกสาร & Compliance

### จุดแข็ง
- เอกสาร ~35 ฉบับ สองภาษา ครอบคลุมตั้งแต่สถาปัตยกรรม, deploy, runbook, คู่มือลูกค้า, คู่มือแอดมิน, checklist ก่อนรับลูกค้า — **นี่คือจุดแข็งที่สุดของโปรเจ็ค** ทีมส่วนใหญ่ไม่มีแม้แต่ 1 ใน 4 ของนี้
- CLAUDE.md คุณภาพสูง — onboarding นักพัฒนาใหม่/AI ได้เร็ว

### จุดอ่อน
- ระบบจับภาพใบหน้า/บุคคล → อยู่ใต้ **PDPA** เต็มรูปแบบ แต่ยังไม่เห็นเอกสาร DPA (Data Processing Agreement), privacy policy, consent flow, สิทธิ์ขอลบข้อมูล (right to erasure)
- เอกสารบางส่วนอาจ drift จากโค้ด — ไม่มีกลไกตรวจ

### เช็คลิสต์
- [x] **P0** (ร่าง) — ✅ 2026-07-17: PDPA package ใน `docs/pdpa/` (README + DPA template + นโยบายเก็บรักษาข้อมูล + ขั้นตอน DSR) อิงความสามารถจริงของระบบ — **ต้องให้ที่ปรึกษากฎหมายตรวจก่อนใช้จริง**
- [x] **P1** — ✅ 2026-07-22: **เตรียมพร้อมสำหรับ legal review** — `docs/pdpa/legal-review-prep.md` (cover memo): แผนที่ข้อกล่าวอ้างทางเทคนิค→หลักฐานในโค้ด+ทดสอบทุกข้อ, แยกสิ่งที่ต้องให้กฎหมาย/ธุรกิจตัดสิน (เพดานความรับผิด, ระยะเก็บ, sub-processor, SLA, cross-border) + คำถามเปิด (สิทธิถูกลบ vs. audit append-only, ฐาน CCTV, consent face); + แก้ 4 เอกสารให้ตรงระบบจริง (retention job รวม, offboarding script, endpoint path `/face`, MFA/RLS/JWT-rotation ใน DPA) — **ยังคงเป็นงานของ counsel ที่จะ sign-off** (วิศวกรรมเตรียมให้ ไม่ใช่ให้คำแนะนำกฎหมาย)
- [ ] **⛔ ภายนอก** — **counsel sign-off เอกสาร PDPA จริง** (ที่ปรึกษากฎหมายที่มีใบอนุญาต) + ธุรกิจกรอกช่องว่าง — ทีมวิศวกรรมเตรียมพร้อมแล้ว (ดู `legal-review-prep.md`) แต่รับรองทางกฎหมายเองไม่ได้
- [ ] **P1** — เพิ่มวันที่ "ตรวจทานล่าสุด" ในหัวเอกสารทุกฉบับ + รอบรีวิวรายไตรมาส
- [x] **P2** — ✅ 2026-07-22: **Security whitepaper** (`docs/security-whitepaper.md`) — 11 หมวด (tenancy/RLS, authN+MFA+key rotation, encryption, data lifecycle+DSR, audit, backup/restore drill, secure SDLC+supply chain, vuln mgmt, compliance posture) กลั่นจาก claim→evidence map; **ซื่อตรง**: ระบุชัดว่ายังไม่มี SOC2/ISO cert + ข้อที่ขึ้นกับ hosting (encryption-at-rest, PITR) ทำเครื่องหมาย ⚙️; ไม่หลุด path/commit ภายใน — ใช้ตอบ security questionnaire ได้ทันที

---

## 12. ลำดับความสำคัญรวม (Action Plan)

> **สถานะ 2026-08-02: P0 ครบ 6/6 · P1/P2 ส่วนใหญ่เสร็จ — ดูหมวด 13 (roadmap ที่เหลือ)** (เพิ่ม MFA enforcement, JWT key rotation, tenant offboarding, frontend store tests, PDPA legal-prep) — รายละเอียด + วันที่/commit อยู่ในเช็คบ็อกซ์ของแต่ละหมวดด้านบน

### ✅ P0 — เสร็จทั้งหมด (17–19 ก.ค. 2026)
token lifecycle (typ/jti/denylist/rotation/logout) · cross-tenant test suite · restore drill (PASSED + log) · CI ครอบ DEV + working tree เคลียร์ · PDPA package (ร่าง + legal-review prep pack — รอ counsel sign-off) · account lockout

### ✅ P1 — เสร็จแล้ว (17–20 ก.ค. 2026)
MFA (TOTP + UI) · Postgres RLS (042 + `ivap_app`) · SLO + burn-rate + Grafana dashboard · coverage ratchet (54) · pipeline auto-resume + per-pipeline metrics · retention cleanup job · ESLint errors → 0 (+ CROSS_FEATURE_DEBT) · E2E business flow + acknowledge alarm (จับบั๊ก cache interceptor + read-your-writes ได้) · JWT key rotation (kid) · Conventional Commits ใช้จริงแล้ว

### ✅ เสร็จเพิ่ม (22 ก.ค. – 2 ส.ค. 2026)
MFA enforcement policy + QR · JWT key rotation (`kid`) · tenant offboarding media purge · frontend store tests (Vitest 97) · PDPA legal-review prep pack · **log PII masking** (+ SQL echo off) · security whitepaper · **upload magic-byte + size caps** · **CD pipeline** (+ SBOM/cosign) · incident-response runbook · **WCAG a11y fixes** (lang/h1) · **migration testing ใน CI** · **Dependabot** · **contract tests** (schemathesis, +แก้ redis aclose bug) · **media→S3 foundation** (+ MinIO + migrate tooling) · **ADR set** (5 records) · **retheme "Command HUD"**

---

## 13. Roadmap สู่ "production-complete" (วิเคราะห์ช่องว่างที่เหลือ)

> P0 ปิดครบ, P1/P2 ส่วนใหญ่เสร็จ ที่เหลือแบ่งเป็น 3 กลุ่มตาม**ความเสี่ยงจริง** ถ้าไม่ทำ

### 🔴 กลุ่ม A — ความเสี่ยงจริงต่อ production (ควรทำก่อน go-live จริง)
1. ~~**Per-pipeline worker metrics + alert**~~ ✅ **เสร็จ 2026-08-02** — recording rules `pipeline:frame_drop_ratio` + `pipeline:inference_latency:p95` + alert `PipelineFrameDropHigh`/`InferenceLatencyHigh` (ร่วมกับ low-fps/reconnect-storm ที่มีอยู่) + Grafana panels
2. **PITR / WAL archiving** (P1) — ตอนนี้มีแค่ backup รายวัน + restore drill; DB ล่มตอนบ่าย = เสียข้อมูลได้ถึง 24 ชม. *ตั้ง `archive_command` + base backup ให้กู้ point-in-time ได้*
3. ~~**Background consumer resilience** (P1)~~ ✅ **เสร็จ ส.ค. 2569** — supervised restart + `ai_vision_consumer_restarts_total`
4. **VRAM-aware admission** — ✅ ส.ค. 69 (`VRAM_ADMISSION_MIN_MB` + heartbeat `cuda_free_mb`)

### 🟡 กลุ่ม B — ความมั่นใจในการเดินระบบ (ทำให้ "รู้ก่อนพัง")
5. **Synthetic monitoring** (P2) — uptime check ภายนอกยิง `/readyz` + login flow เป็นระยะ
6. **Chaos test** (P2) — ดึง RTSP หลุด / restart Redis แล้ววัดว่า pipeline ฟื้นเองใน N วินาที (พิสูจน์คำโฆษณา auto-resume)
7. **company_id lint/CI guard** (P1) — ✅ `scripts/check_tenant_company_id.py` + CI

### 🟢 กลุ่ม C — governance/คุณภาพ (ไม่บล็อกเทคนิค แต่ลูกค้า enterprise ถาม)
8. API deprecation policy (header `Sunset`/`Deprecation`) · doc "ตรวจทานล่าสุด" + รอบไตรมาส · commitlint hook · bundle-size budget · mutation testing (security/tenancy) · split `create_app()` · service file-size convention · tenant data-lifecycle doc

### ⛔ ปิดเองไม่ได้ (ต้องคน/นอกโค้ด)
- **PDPA counsel sign-off** — เอกสารพร้อม (`docs/pdpa/legal-review-prep.md`) รอที่ปรึกษากฎหมาย + ธุรกิจกรอกช่องว่าง
- **Branch protection บน GitHub** — ตั้งใน repo settings UI
- **Penetration test ภายนอก** + **SOC2/ISO gap analysis** — จ้างผู้ตรวจอิสระ (เริ่มได้เพราะ audit log + ops docs พร้อม)

**สรุป**: ระบบพร้อมระดับ "ปิด P0/P1 ครบ + security posture แข็ง" แล้ว ช่องว่างที่เหลือ**ไม่ใช่เรื่องความปลอดภัยหรือ tenancy** (ปิดหมดแล้ว) แต่เป็น **durability ของ DB (A#2 — PITR)** + resilience ของ background consumer (A#3) เป็นลำดับถัดไป (A#1 pipeline observability ปิดแล้ว)

---

*เอกสารนี้สร้างจากการรีวิวโค้ด — อัปเดตล่าสุด 2 ส.ค. 2026 (branch DEV) · อัปเดตเช็คบ็อกซ์เมื่อปิดแต่ละข้อ และรีวิวซ้ำทุกไตรมาส*
