# Local CI / CI ท้องถิ่น

EN · Short substitute for GitHub Actions when billing skips CI. Runs the same blocking gates locally and exits non-zero on failure.

TH · สคริปต์แทน GitHub Actions เมื่อข้าม CI (billing) — รันเกตสำคัญบนเครื่อง และคืน exit code ≠ 0 เมื่อมี gate ล้ม

## Usage / วิธีใช้

From repo root / จากรากโปรเจกต์:

```powershell
# Windows PowerShell
.\scripts\local-ci.ps1
.\scripts\local-ci.ps1 -ComposeConfig          # also validate docker compose config
.\scripts\local-ci.ps1 -Quick                  # skip mypy + FE production build
.\scripts\local-ci.ps1 -SkipFrontend           # backend only
.\scripts\local-ci.ps1 -SkipBackend            # frontend only
.\scripts\local-ci.ps1 -SkipNpmCi              # reuse existing node_modules
```

```bash
# Linux / macOS / Git Bash
chmod +x scripts/local-ci.sh
./scripts/local-ci.sh
./scripts/local-ci.sh --compose-config
./scripts/local-ci.sh --quick
./scripts/local-ci.sh --skip-frontend
./scripts/local-ci.sh --skip-backend
./scripts/local-ci.sh --skip-npm-ci
```

## Gates mirrored / เกตที่เทียบกับ CI

| Gate | CI job | Local |
|------|--------|-------|
| `ruff check` + `ruff format --check` | backend | yes |
| `mypy` | backend | yes (skip with `-Quick`) |
| `check_tenant_company_id.py` | backend | yes |
| `pytest -m "not contract"` + cov ≥55 | backend | yes (SQLite/FakeRedis via conftest) |
| `npm run i18n:check` | frontend | yes |
| `nx lint` / `nx test` / `nx build --configuration=production` | frontend | yes (full `frontend` project, not `affected`) |
| `helm lint` (+ template) | helm | if `helm` on PATH, else skip |
| `docker compose config` | — | optional (`-ComposeConfig`) |

**Not run locally by default:** contract/schemathesis, migrations job, render-smoke Docker image, security (pip-audit/npm audit/gitleaks/Trivy), e2e against staging, promtool.

## Prerequisites / สิ่งที่ต้องมี

- Python 3.12+ preferred (3.11 often OK). Prefer `backend/.venv` with `requirements.txt` + `requirements-dev.txt`.
- Node 20 + npm (frontend). First run may `npm ci --legacy-peer-deps`.
- Optional: `helm` v3, Docker (for `-ComposeConfig` only — script never runs `docker compose down`).
- Pytest sets CI-like `DATABASE_URL` / `REDIS_URL` env defaults so `Settings()` can import; tests still use SQLite + FakeRedis via `conftest`.
- `-ComposeConfig` will briefly stub an empty `backend/.env` if missing (required by compose `env_file`), then remove the empty stub.

## Against a PR branch / ตรวจ PR

```powershell
git fetch origin <pr-branch>
git worktree add ..\AI_VISION_new_wt\pr-NN <pr-branch>
cd ..\AI_VISION_new_wt\pr-NN
.\scripts\local-ci.ps1 -ComposeConfig
```

If the PR branch is older than this script, copy `scripts/local-ci.ps1` from `DEV` into that worktree, or merge `origin/DEV` into a temp worktree first.
