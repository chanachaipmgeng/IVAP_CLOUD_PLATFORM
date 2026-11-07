#!/usr/bin/env bash
# Local CI substitute — mirrors important GitHub Actions gates when Actions are skipped (billing).
#
# Usage (repo root):
#   ./scripts/local-ci.sh
#   ./scripts/local-ci.sh --skip-frontend
#   ./scripts/local-ci.sh --skip-backend
#   ./scripts/local-ci.sh --skip-helm
#   ./scripts/local-ci.sh --compose-config
#   ./scripts/local-ci.sh --quick
#
# Exit non-zero on any failed gate. Missing helm → WARN skip.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

SKIP_BACKEND=0
SKIP_FRONTEND=0
SKIP_HELM=0
COMPOSE_CONFIG=0
QUICK=0
SKIP_NPM_CI=0
FAILED=0
STARTED=$(date +%s)

for arg in "$@"; do
  case "$arg" in
    --skip-backend) SKIP_BACKEND=1 ;;
    --skip-frontend) SKIP_FRONTEND=1 ;;
    --skip-helm) SKIP_HELM=1 ;;
    --compose-config) COMPOSE_CONFIG=1 ;;
    --quick) QUICK=1 ;;
    --skip-npm-ci) SKIP_NPM_CI=1 ;;
    -h|--help)
      sed -n '2,14p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown arg: $arg" >&2
      exit 2
      ;;
  esac
done

step() { printf '\n=== %s ===\n' "$1"; }

gate() {
  local name="$1"
  shift
  step "$name"
  local t0
  t0=$(date +%s)
  if "$@"; then
    printf 'PASS  %s (%ss)\n' "$name" "$(( $(date +%s) - t0 ))"
  else
    FAILED=$((FAILED + 1))
    printf 'FAIL  %s\n' "$name" >&2
  fi
}

resolve_python() {
  if [[ -x backend/.venv/bin/python ]]; then
    echo backend/.venv/bin/python
  elif command -v python3 >/dev/null 2>&1; then
    command -v python3
  else
    echo "Python not found" >&2
    exit 1
  fi
}

echo "IVAP local-ci"
echo "  Repo: $REPO_ROOT"
echo "  Time: $(date -Iseconds)"

if [[ "$SKIP_BACKEND" -eq 0 ]]; then
  PY="$(resolve_python)"
  echo "Python: $PY"
  pushd backend >/dev/null
  if ! "$PY" -c "import ruff, mypy, pytest" 2>/dev/null; then
    echo "Installing backend requirements + requirements-dev.txt ..."
    "$PY" -m pip install -q -r requirements.txt -r requirements-dev.txt pytest-cov
  fi
  gate "backend ruff check" "$PY" -m ruff check .
  gate "backend ruff format --check" "$PY" -m ruff format --check .
  if [[ "$QUICK" -eq 0 ]]; then
    gate "backend mypy" "$PY" -m mypy
  else
    echo "SKIP  backend mypy (--quick)"
  fi
  gate "check_tenant_company_id" "$PY" scripts/check_tenant_company_id.py

  TMP="${TMPDIR:-/tmp}/ivap-local-ci"
  mkdir -p "$TMP"/{snapshots,clips,playground,floor_plans,camera_streams,model_artifacts,models_store,datasets}
  # Settings() requires these at import; conftest still uses SQLite + FakeRedis.
  export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db}"
  export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
  export RATELIMIT_STORAGE_URI="${RATELIMIT_STORAGE_URI:-redis://localhost:6379/0}"
  export SECRET_KEY="${SECRET_KEY:-test-secret-key}"
  export APP_NAME="${APP_NAME:-AI Vision Local CI}"
  export SNAPSHOTS_DIR="$TMP/snapshots"
  export CLIPS_DIR="$TMP/clips"
  export PLAYGROUND_DIR="$TMP/playground"
  export FLOOR_PLAN_DIR="$TMP/floor_plans"
  export CAMERA_STREAMS_DIR="$TMP/camera_streams"
  export MODEL_ARTIFACTS_DIR="$TMP/model_artifacts"
  export MODELS_DIR="$TMP/models_store"
  export DATASETS_DIR="$TMP/datasets"

  gate "backend pytest (not contract)" \
    "$PY" -m pytest tests/ -m "not contract" --tb=short \
      --cov=app --cov-report=term-missing --cov-fail-under=55
  popd >/dev/null
else
  echo "SKIP  backend (--skip-backend)"
fi

if [[ "$SKIP_FRONTEND" -eq 0 ]]; then
  pushd frontend >/dev/null
  if [[ ! -d node_modules ]]; then
    gate "frontend npm ci" npm ci --legacy-peer-deps
  elif [[ "$SKIP_NPM_CI" -eq 0 ]] && [[ package-lock.json -nt node_modules ]]; then
    gate "frontend npm ci (lockfile newer)" npm ci --legacy-peer-deps
  fi
  gate "frontend i18n:check" npm run i18n:check
  gate "frontend nx lint" npx nx run frontend:lint
  gate "frontend nx test" npx nx run frontend:test --watch=false --coverage
  if [[ "$QUICK" -eq 0 ]]; then
    gate "frontend nx build production" npx nx run frontend:build --configuration=production
  else
    echo "SKIP  frontend build (--quick)"
  fi
  popd >/dev/null
else
  echo "SKIP  frontend (--skip-frontend)"
fi

if [[ "$SKIP_HELM" -eq 0 ]]; then
  if command -v helm >/dev/null 2>&1; then
    gate "helm lint" helm lint deploy/helm/ivap
    gate "helm template" bash -c 'helm template ivap deploy/helm/ivap >/dev/null'
  else
    echo "SKIP  helm (not installed)"
  fi
else
  echo "SKIP  helm (--skip-helm)"
fi

if [[ "$COMPOSE_CONFIG" -eq 1 ]]; then
  if command -v docker >/dev/null 2>&1; then
    STUBBED_ENV=0
    if [[ ! -f backend/.env ]]; then
      : > backend/.env
      STUBBED_ENV=1
      echo "NOTE  created empty backend/.env stub for compose config"
    fi
    gate "docker compose config" docker compose -f docker-compose.yml config --quiet
    if [[ "$STUBBED_ENV" -eq 1 ]] && [[ ! -s backend/.env ]]; then
      rm -f backend/.env
    fi
  else
    echo "SKIP  docker compose config (docker not found)"
  fi
fi

ELAPSED=$(( $(date +%s) - STARTED ))
echo
if [[ "$FAILED" -gt 0 ]]; then
  echo "local-ci FAILED ($FAILED gate(s)) in ${ELAPSED}s" >&2
  exit 1
fi
echo "local-ci PASSED in ${ELAPSED}s"
exit 0
