#!/usr/bin/env bash
# Compose chaos runner — safe default: --dry-run
#
#   ./chaos/compose-chaos.sh --dry-run
#   ./chaos/compose-chaos.sh list
#   ./chaos/compose-chaos.sh worker-kill --dry-run
#   ./chaos/compose-chaos.sh redis-restart
#   ./chaos/compose-chaos.sh postgres-restart
#
# Run from repo root. Does not use force-delete volumes.
set -euo pipefail

DRY_RUN=0
ACTION=""
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

usage() {
  sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage 0 ;;
    list|worker-kill|redis-restart|postgres-restart|pgbouncer-restart)
      ACTION="$1"; shift ;;
    *)
      if [[ -z "$ACTION" ]]; then ACTION="$1"; shift
      else echo "unknown arg: $1" >&2; usage 1
      fi
      ;;
  esac
done

# Default invocation with only --dry-run → show plan for all scenarios
if [[ -z "$ACTION" ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    ACTION="all-dry"
  else
    ACTION="list"
  fi
fi

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "DRY-RUN: $*"
  else
    echo "EXEC: $*"
    "$@"
  fi
}

list_scenarios() {
  cat <<'EOF'
worker-kill       — SIGKILL worker container, then bring it back
redis-restart     — restart Redis (streams / pubsub / locks)
postgres-restart  — restart Postgres (PgBouncer may buffer briefly)
pgbouncer-restart — restart PgBouncer only
EOF
}

case "$ACTION" in
  list)
    list_scenarios
    exit 0
    ;;
  all-dry)
    DRY_RUN=1
    echo "=== compose chaos plan (all) ==="
    list_scenarios
    echo
    run docker compose kill worker
    run docker compose up -d worker
    run docker compose restart redis
    run docker compose restart postgres
    run docker compose restart pgbouncer
    echo "DRY-RUN complete — no containers changed."
    exit 0
    ;;
  worker-kill)
    echo "=== chaos: worker-kill ==="
    run docker compose kill worker
    run docker compose up -d worker
    echo "Check pipeline status channel + worker logs for resume/ack."
    ;;
  redis-restart)
    echo "=== chaos: redis-restart ==="
    run docker compose restart redis
    echo "Check API /readyz and event consumer lag metrics."
    ;;
  postgres-restart)
    echo "=== chaos: postgres-restart ==="
    run docker compose restart postgres
    echo "Check pgbouncer + API /readyz; avoid concurrent heavy migrations."
    ;;
  pgbouncer-restart)
    echo "=== chaos: pgbouncer-restart ==="
    run docker compose restart pgbouncer
    ;;
  *)
    echo "unknown action: $ACTION" >&2
    usage 1
    ;;
esac

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "DRY-RUN complete — no containers changed."
fi
