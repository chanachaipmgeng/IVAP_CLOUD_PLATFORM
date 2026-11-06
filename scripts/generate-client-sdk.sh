#!/usr/bin/env bash
# Stub: generate typed API clients from docs/openapi.json.
#
# This is intentionally a thin wrapper — pin generator versions in CI once a
# consumer (mobile / partner integration) needs a published SDK. Until then,
# keep OpenAPI fresh via `python -m scripts.export_openapi` (backend/).
#
# Prereqs (pick one):
#   - npx @openapitools/openapi-generator-cli
#   - openapi-generator (Java) on PATH
#   - docker run openapitools/openapi-generator-cli
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SPEC="${ROOT}/docs/openapi.json"
OUT_TS="${ROOT}/sdk/typescript"
OUT_PY="${ROOT}/sdk/python"

if [[ ! -f "$SPEC" ]]; then
  echo "Missing $SPEC — run: cd backend && python -m scripts.export_openapi" >&2
  exit 1
fi

if [[ "${1:-}" == "--dry-run" ]]; then
  echo "DRY-RUN OK: would generate TypeScript → ${OUT_TS} and Python → ${OUT_PY} from ${SPEC}"
  exit 0
fi

GEN=(npx --yes @openapitools/openapi-generator-cli@2.13.4)
if ! command -v npx >/dev/null 2>&1; then
  echo "npx not found; install Node 20+ or run with Docker (see docs/api-versioning.md)." >&2
  exit 1
fi

mkdir -p "$OUT_TS" "$OUT_PY"
"${GEN[@]}" generate -i "$SPEC" -g typescript-fetch -o "$OUT_TS" --skip-validate-spec
"${GEN[@]}" generate -i "$SPEC" -g python -o "$OUT_PY" --skip-validate-spec
echo "SDK stub generated under sdk/ (not published)."
