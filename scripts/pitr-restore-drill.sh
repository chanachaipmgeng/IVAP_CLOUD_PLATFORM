#!/usr/bin/env bash
# ============================================================
# IVAP — PITR restore-drill checklist
# Usage:
#   ./scripts/pitr-restore-drill.sh --dry-run
#   ./scripts/pitr-restore-drill.sh --provider cnpg|patroni|managed
#
# Safe by default: --dry-run (or no --execute) only prints the checklist.
# Never targets the live production Cluster name for in-place overwrite.
# Logical dump drills: ./scripts/backup-restore-drill.sh
# Docs: docs/postgres-ha-และ-backup.md · deploy/postgres-ha/
# ============================================================
set -euo pipefail

DRY_RUN=1
PROVIDER="cnpg"
TARGET_TIME=""
EXECUTE=0

usage() {
  sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --execute) EXECUTE=1; DRY_RUN=0; shift ;;
    --provider) PROVIDER="${2:?}"; shift 2 ;;
    --target-time) TARGET_TIME="${2:?}"; shift 2 ;;
    -h|--help) usage 0 ;;
    *) echo "unknown arg: $1" >&2; usage 1 ;;
  esac
done

TARGET_TIME="${TARGET_TIME:-$(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u +%Y-%m-%dT%H:%M:%SZ)}"

echo "=== IVAP PITR restore drill — $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo "provider=$PROVIDER target_time=$TARGET_TIME dry_run=$DRY_RUN execute=$EXECUTE"
echo

step() { echo "[ ] $1"; }
note() { echo "    → $1"; }

step "Confirm continuous backup / WAL archive is healthy (RPO ≤ 5 min)"
case "$PROVIDER" in
  cnpg)
    note "kubectl -n ivap-data get cluster ivap-pg"
    note "kubectl -n ivap-data get backup,scheduledbackup"
    note "Inspect barmanObjectStore destination for recent WALs"
    ;;
  patroni)
    note "patronictl list ; check archive_command success in PG logs"
    note "wal-g backup-list  OR  pgbackrest info"
    ;;
  managed)
    note "Cloud console: automated backups + PITR window ≥ 7 days"
    ;;
  *)
    echo "unsupported provider: $PROVIDER" >&2
    exit 2
    ;;
esac

step "Create an isolated restore target (never reuse live Cluster/DB name)"
case "$PROVIDER" in
  cnpg)
    note "Apply recovery Cluster sketch (ivap-pg-pitr-drill) from deploy/postgres-ha/cloudnative-pg-cluster.yaml"
    note "Set recoveryTarget.targetTime=$TARGET_TIME"
    ;;
  patroni)
    note "Provision empty PG data dir; restore base backup + WAL to $TARGET_TIME"
    ;;
  managed)
    note "Create restore instance / PITR clone into a new endpoint"
    ;;
esac

step "Point a throwaway PgBouncer / psql client at the drill endpoint"
step "Verify schema + row samples (companies, users, cameras, pipelines, audit_logs)"
step "Record dump/restore timings in docs/postgres-ha-และ-backup.md drill log"
step "Tear down the drill cluster/instance"

echo
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "DRY-RUN complete — no cluster changes made."
  echo "Re-run with --execute only from an ops workstation after filling S3/credentials."
  exit 0
fi

echo "EXECUTE mode: this script does not auto-apply manifests (safety)."
echo "Run the kubectl/cloud steps above manually, then tick the checklist."
exit 0
