# Threat model (STRIDE-lite)

Lightweight STRIDE review for IVAP’s multi-tenant SaaS surface. This is not a
full formal threat model; it tracks the highest-value trust boundaries for
auth, tenancy, media, and the AI worker. Pair with `SECURITY.md`,
`docs/security-whitepaper.md`, and `docs/pentest-checklist.md`.

## Trust boundaries

| Boundary | Components | Assets |
|----------|------------|--------|
| Browser ↔ API | Angular SPA, FastAPI `/api/v1`, nginx | JWTs, tenant data, audit |
| API ↔ Postgres / Redis | PgBouncer, RLS role `ivap_app`, Redis streams | embeddings, events, sessions |
| API ↔ Worker | Redis task queue / pubsub, shared media volumes or S3 | RTSP frames, model weights, clips |
| Worker ↔ cameras | RTSP / NVDEC | live video |
| Ops ↔ cluster | GHCR images, Helm, cosign, SBOM | deploy credentials |

## STRIDE-lite by domain

### Auth & session

| Threat | Example | Mitigations (current) |
|--------|---------|------------------------|
| Spoofing | Stolen access token | Short-lived JWT + `kid` keyring; refresh single-use; `jti` denylist + per-user `iat` cutoff |
| Tampering | Altered claims | Signed JWT; MFA `mfa_pending` claim stamped at issue |
| Repudiation | “I didn’t change that user” | Append-only `audit_logs` (DB trigger); export for SIEM |
| Info disclosure | Token in logs | PII/secret scrubber on log records |
| DoS | Credential stuffing | Per-IP login rate limit + per-account lockout |
| Elevation | User → admin | RBAC `require_permission`; MFA required roles |

### Multi-tenant isolation

| Threat | Example | Mitigations |
|--------|---------|-------------|
| Spoofing | Call with another `company_id` | `resolve_tenant_company_id*`; superadmin-only cross-tenant |
| Tampering | Cross-tenant UPDATE | PostgreSQL RLS `ivap_tenant_isolation` FORCE; non-superuser runtime role |
| Info disclosure | List cameras of peer tenant | Service + RLS; tests in `test_cross_tenant_isolation.py` |
| Elevation | Feature-flag override abuse | `OVERRIDABLE_FEATURE_KEYS` whitelist; company dialog gated |

### Media (snapshots, clips, logos, previews)

| Threat | Example | Mitigations |
|--------|---------|-------------|
| Tampering | Overwrite another tenant’s clip URL | Write-once uuid filenames; DB stores stable path |
| Info disclosure | Guess `/snapshots/...` | Auth on API; nginx immutable cache; S3 presigned GET when enabled |
| DoS | Huge upload | Upload size caps; retention / orphan sweep |
| Elevation | Path traversal into host FS | Media storage service; offboarding script for purge |

### AI worker / inference

| Threat | Example | Mitigations |
|--------|---------|-------------|
| Spoofing | Fake pipeline control message | Redis control channel scoped by pipeline id; DB status ack |
| Tampering | Swap model weights mid-run | Platform catalog + file path under `MODELS_DIR`; checksums in governance (Phase 2+) |
| Info disclosure | Frame leakage across pipelines | Per-pipeline runner; face lock per wrapper instance |
| DoS | OOM / reconnect storm | Shared model cache; pipeline health metrics + alerts |
| Elevation | Arbitrary code in custom adapter | Adapter allowlist; custom logic runs in worker process only |

## Out of scope (here)

Physical camera compromise, customer NVR networks, and third-party SaaS
misconfiguration are out of product scope (see `SECURITY.md`).

## Review cadence

Revisit this model when adding auth providers (SSO/SCIM), new media backends,
or a new inference backend (e.g. Triton default-on). Record material changes in
`CHANGELOG.md` and keep `docs/pentest-checklist.md` aligned.
