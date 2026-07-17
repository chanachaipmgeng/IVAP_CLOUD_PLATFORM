#!/usr/bin/env bash
# ============================================================
# IVAP — Backup/Restore Drill (non-destructive)
# Usage: ./scripts/backup-restore-drill.sh [postgres_container]
#
# Proves the backup actually restores: dumps the live DB, restores it into a
# throwaway database on the same server, compares table counts + key row
# counts, then drops the throwaway DB. Prints timings for the RTO/RPO log
# in docs/postgres-ha-และ-backup.md.
# ============================================================
set -euo pipefail

PG_CONTAINER="${1:-ai_vision-postgres-1}"
PG_USER="${POSTGRES_USER:-ai_vision_user}"
PG_DB="${POSTGRES_DB:-ai_vision_db}"
DRILL_DB="ivap_drill_restore"
DUMP_FILE="$(mktemp -t ivap_drill_XXXX.dump)"

psql_src() { docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" -tAc "$1"; }
psql_admin() { docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d postgres -tAc "$1"; }
psql_drill() { docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$DRILL_DB" -tAc "$1"; }

cleanup() {
  psql_admin "DROP DATABASE IF EXISTS ${DRILL_DB} WITH (FORCE);" >/dev/null 2>&1 || true
  rm -f "$DUMP_FILE"
}
trap cleanup EXIT

echo "=== IVAP backup/restore drill — $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo "container=$PG_CONTAINER db=$PG_DB"

echo "[1/4] pg_dump (custom format)..."
t0=$(date +%s)
docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" --format=custom > "$DUMP_FILE"
t1=$(date +%s)
echo "      dump: $(du -h "$DUMP_FILE" | cut -f1) in $((t1 - t0))s"

echo "[2/4] restore into throwaway db '${DRILL_DB}'..."
psql_admin "DROP DATABASE IF EXISTS ${DRILL_DB} WITH (FORCE);" >/dev/null
psql_admin "CREATE DATABASE ${DRILL_DB};" >/dev/null
t2=$(date +%s)
# --no-owner: the drill DB may be owned differently; schema/data is what we verify.
docker exec -i "$PG_CONTAINER" pg_restore -U "$PG_USER" -d "$DRILL_DB" --no-owner < "$DUMP_FILE" || true
t3=$(date +%s)
echo "      restore: $((t3 - t2))s"

echo "[3/4] verify..."
fail=0
src_tables=$(psql_src "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")
dst_tables=$(psql_drill "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")
echo "      tables: source=$src_tables restored=$dst_tables"
[ "$src_tables" = "$dst_tables" ] || { echo "      ✗ table count mismatch"; fail=1; }

for tbl in companies users cameras pipelines events audit_logs; do
  src_n=$(psql_src "SELECT count(*) FROM ${tbl};" 2>/dev/null || echo "?")
  dst_n=$(psql_drill "SELECT count(*) FROM ${tbl};" 2>/dev/null || echo "?")
  status="✓"
  [ "$src_n" = "$dst_n" ] || { status="✗"; fail=1; }
  echo "      $status $tbl: source=$src_n restored=$dst_n"
done

echo "[4/4] drop throwaway db..."
# (handled by the EXIT trap)

echo ""
if [ "$fail" -eq 0 ]; then
  echo "=== DRILL PASSED — dump $((t1 - t0))s, restore $((t3 - t2))s, total $((t3 - t0))s ==="
  echo "Record this run in docs/postgres-ha-และ-backup.md (ตาราง Drill log)."
else
  echo "=== DRILL FAILED — investigate before trusting backups ==="
  exit 1
fi
