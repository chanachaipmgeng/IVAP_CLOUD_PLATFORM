# Contributing to IVAP

Thanks for helping build the Intelligent Video Analytics Platform. This guide
covers the day-to-day workflow; architecture, conventions and gotchas live in
[`CLAUDE.md`](CLAUDE.md) / [`AGENTS.md`](AGENTS.md) and the Thai docs under
[`docs/`](docs/README.md). When the docs and the code disagree, the code wins —
please fix the doc in the same PR.

## Toolchain

| Component | Version | Pinned by |
|-----------|---------|-----------|
| Python (API + worker) | **3.12** | `backend/.python-version`, `backend/Dockerfile*`, CI |
| Node.js / npm (frontend) | **20.x** / npm ≥ 10 | `frontend/.nvmrc`, `engines` in `frontend/package.json`, `frontend/Dockerfile` |
| Docker + Compose v2 | current | — |
| NVIDIA Container Toolkit | optional | only for the GPU worker |

Use `pyenv` / `uv` and `nvm` / `fnm` to pick the versions up automatically.
The frontend uses **npm** (not pnpm/yarn) — `package-lock.json` is the source
of truth; install with `npm ci --legacy-peer-deps`.

## Development setup

```bash
git clone https://github.com/chanachaipmgeng/IVAP_CLOUD_PLATFORM.git
cd IVAP_CLOUD_PLATFORM

# infra only (PostgreSQL + pgvector, Redis)
docker compose up -d postgres redis
docker compose --profile init run --rm db-init      # migrations + seed

# backend
cd backend
python -m venv .venv && . .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt ruff pytest-cov
cp .env.example .env                                  # then point DB/Redis at localhost
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# frontend (new terminal)
cd frontend
npm ci --legacy-peer-deps
npx nx serve frontend --host 0.0.0.0 --port 4200     # proxies /api → :8000
```

Full-stack with the AI worker: see **Quick Start (Docker)** in
[`README.md`](README.md). The AI worker needs CUDA; for API + UI work it is
optional. Seed credentials are in the README (`admin@ivap.io / password123`).

Optional but recommended — install the pre-commit hooks once:

```bash
pip install pre-commit
pre-commit install
```

They run ruff (lint + format), prettier, gitleaks, private-key and
large-file checks on every commit. Run `pre-commit run --all-files` to check
the whole tree.

## Branches

- `DEV` — integration branch; all PRs target `DEV`.
- `main` — release branch; the CD workflow builds, signs and publishes images
  from it. `DEV` is merged into `main` by the maintainer.
- Feature branches: `<type>/<short-kebab-description>` where `type` is one of
  `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`, `perf`,
  e.g. `feat/pipeline-roi-editor`, `fix/event-consumer-dedup`.
  Agent-generated branches use the `cursor/` / `claude/` prefixes.
- Never force-push to `DEV` or `main`. Rebase your own branch freely before
  it has reviewers.

## Commits — Conventional Commits

```
<type>(<scope>): <imperative summary ≤ 72 chars>

<body: what and why, not how>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`,
`ci`, `chore`, `revert`. Common scopes: `api`, `worker`, `frontend`, `auth`,
`pipelines`, `events`, `media`, `ai-studio`, `helm`, `compose`, `docs`.
Add `BREAKING CHANGE:` in the footer (or `!` after the type) for anything that
changes a public API, an env var, or requires a migration/redeploy step.

Thai or English is fine in the body; keep the summary line in English so
`git log --oneline` stays scannable.

## Before you open a PR

### Backend (`cd backend`)

```bash
ruff check app/                              # lint — do not change rule selection in pyproject.toml casually
python scripts/check_tenant_company_id.py    # tenant-scoping heuristic
pytest tests/ -m "not contract" --tb=short --cov=app --cov-fail-under=75
pytest tests/ -m contract --no-cov           # schemathesis (needs Redis; slower)
```

Tests run on in-memory SQLite + FakeRedis; the env vars CI sets are listed in
`.github/workflows/ci.yml` (`DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `*_DIR`).
Schema changes need an Alembic migration (`alembic revision --autogenerate`)
**and** the `ivap_tenant_isolation` RLS policy for any new table with
`company_id` — copy from `042_tenant_rls.py`.

### Frontend (`cd frontend`)

```bash
npm run i18n:check                                     # en.json and th.json must have identical key sets
npx nx affected -t lint                                # ESLint — errors block merge
npx nx test frontend --watch=false                     # Vitest + coverage thresholds
npx nx build frontend --configuration production       # prod build must succeed
PLAYWRIGHT_BASE_URL=http://127.0.0.1:4200 npx playwright test business-flow   # e2e against the dev server
```

Every user-visible string goes through `translate`; dialogs/panels follow the
M3 conventions in `docs/frontend-ui-chrome.md`.

### Infra

```bash
helm lint deploy/helm/ivap && helm template ivap deploy/helm/ivap > /dev/null
docker run --rm --entrypoint promtool -v "$PWD/prometheus:/prometheus:ro" \
  prom/prometheus:v2.54.1 check rules /prometheus/alert.rules.yml
```

## Pull request checklist

- [ ] Branch targets `DEV`; title follows Conventional Commits.
- [ ] Description says **what** changed and **why**; links the plan/kanban card or issue.
- [ ] Backend: `ruff check app/` clean, pytest green, coverage floor met, migration + RLS policy included if schema changed.
- [ ] Frontend: `i18n:check`, lint, vitest and production build pass; no hardcoded strings; no `../` or cross-feature imports.
- [ ] Mutations that touch tenant data or security call `audit_service.record(...)`.
- [ ] No secrets, `.env`, dumps, model weights, certs or screenshots-of-real-data committed (`git status --ignored` is your friend; CI runs gitleaks/Trivy).
- [ ] Docs updated where behaviour changed (`README.md`, `CLAUDE.md`, `docs/`, Product Hub `SCREENS` for new routes); `CHANGELOG.md` **Unreleased** section has an entry for user-visible changes.
- [ ] Screenshots / short recording attached for UI changes.

CI must be green before merge; `.github/CODEOWNERS` review is required for
security-sensitive paths.

## Reporting bugs and security issues

Bugs and feature requests: GitHub Issues with reproduction steps, expected vs.
actual behaviour, and the commit SHA / image tag.

Security vulnerabilities: **do not** open a public issue — follow
[`SECURITY.md`](SECURITY.md).

## License

IVAP is proprietary software (see [`LICENSE`](LICENSE)). By contributing you
agree that your contributions become part of the Software and are owned by
the copyright holder under the terms of your employment, contractor or
collaboration agreement. Do not add third-party code or model weights whose
license is incompatible with closed-source commercial use without flagging
it in the PR (Ultralytics YOLO is AGPL-3.0 and is covered separately — see
the third-party section of `LICENSE`).
