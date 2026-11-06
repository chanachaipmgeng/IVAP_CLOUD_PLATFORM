# Security Policy

IVAP is a multi-tenant SaaS that processes camera footage and personal data
(face embeddings, PPE compliance events). We take vulnerability reports
seriously and ask that you follow the process below.

## Supported versions

| Branch / tag | Supported |
|--------------|-----------|
| `main` (released images, signed with cosign) | Yes |
| `DEV` (integration branch) | Security fixes land here first |
| Anything else (`cursor/*`, `claude/*`, `archive/*`) | No |

Only the latest container images published from `main` receive fixes.

## Reporting a vulnerability

**Please do not open a public GitHub issue for security problems.**

1. Use GitHub's private vulnerability reporting on this repository
   (*Security → Report a vulnerability*), **or**
2. Email the maintainer listed in `.github/CODEOWNERS` with the subject
   `[IVAP SECURITY] <short title>`. Encrypt with PGP if the report contains
   exploit details or customer data (request a key in the first message).

Include:

- affected component (API, worker, frontend, Helm chart, compose, docs) and
  version / commit SHA,
- reproduction steps or a proof of concept,
- impact assessment (tenant isolation bypass, data exposure, RCE, DoS, ...),
- whether the issue is already public.

### What to expect

| Step | Target |
|------|--------|
| Acknowledgement | within 3 business days |
| Triage + severity (CVSS v3.1) | within 7 business days |
| Fix or mitigation for Critical/High | as soon as practicable; we will keep you updated at least weekly |
| Public disclosure | coordinated with the reporter after a fix is released; default embargo 90 days |

We currently do not run a paid bug-bounty program. We are happy to credit
reporters in the release notes / `CHANGELOG.md` unless they prefer to stay
anonymous.

## Scope

In scope:

- `backend/app` (FastAPI API, auth, RBAC, RLS, audit), `backend/worker`
- `frontend/apps/frontend` (Angular SPA) and `frontend/nginx*.conf`
- `docker-compose*.yml`, `deploy/helm`, `deploy/postgres-init`
- CI/CD workflows under `.github/workflows`

Out of scope:

- vulnerabilities in third-party services you operate yourself (your
  PostgreSQL, Redis, Kafka, cameras, NVRs),
- issues that require physical access or a compromised host,
- findings in `legacy/` and `cityguard/` (archived material, not deployed),
- rate-limit tuning disputes without a demonstrated bypass,
- social engineering of maintainers or customers.

## Security-relevant design notes

For reviewers, the main controls are documented in:

- `docs/security-whitepaper.md` — JWT `kid` rotation, single-use refresh
  tokens, per-account lockout, MFA policy, RBAC, PostgreSQL Row-Level
  Security, append-only audit log, PII log scrubbing
- `docs/threat-model.md` — STRIDE-lite for auth, multi-tenant, media, worker
- `docs/pentest-checklist.md` — pre-engagement pentest checklist
- `docs/ความปลอดภัยและการปฏิบัติการ.md` — key rotation and tenant
  offboarding runbooks
- `docs/incident-response.md` / `docs/pdpa/` — incident handling and PDPA
  obligations

Secrets must never be committed: `.env*` (except `.env.example`), TLS keys,
database dumps and model weights are gitignored, and CI runs `gitleaks`,
`pip-audit`, `npm audit`, Trivy, and a **license gate**
(`scripts/check_licenses.py` — GPL-only / AGPL fail; Ultralytics AGPL is the
documented exception in `LICENSE`) on every push. If you find a committed
secret, report it through the channel above so it can be rotated before it
is removed from history.

## SBOM (software bill of materials)

Every CD image build (`.github/workflows/cd.yml`) generates an SPDX JSON SBOM
with [Syft](https://github.com/anchore/syft), uploads it as a workflow
artifact, and attests it to the image digest with cosign (keyless OIDC).

On **version tag pushes** (`v*`), the same workflow also attaches
`sbom-api.spdx.json`, `sbom-frontend.spdx.json`, and
`sbom-worker-cpu.spdx.json` as **GitHub Release assets** for that tag so
customers and auditors can download the bill of materials without GHCR
access. Verify an image attestation with:

```bash
cosign verify-attestation --type spdxjson \
  ghcr.io/<org>/IVAP_CLOUD_PLATFORM-api@sha256:<digest>
```

## Audit log export & SIEM

Superadmins can pull compliance evidence via:

- `GET /api/v1/superadmin/audit-logs/export?fmt=json`
- `GET /api/v1/superadmin/audit-logs/export?fmt=csv`

Filter with `company_id`, `user_id`, `action`, `resource_type`, and `limit`.
Ship JSON lines to a SIEM by curling on a schedule, or scrape the platform’s
existing **Loki** stack (API/worker structured logs already carry `request_id`
and scrubbed fields). Optional syslog forwarding: point Promtail / Fluent Bit
at the API container stdout, or run a small cron that POSTs the JSON export
to your collector; do **not** enable unauthenticated syslog listeners on the
public network.
