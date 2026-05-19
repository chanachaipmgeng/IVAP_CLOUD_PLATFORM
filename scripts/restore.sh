#!/usr/bin/env bash
# ============================================================
# IVAP Cloud Platform — Restore Script
# Usage: ./scripts/restore.sh <backup_dir>
# Restores PostgreSQL database from a backup created by backup.sh
# ============================================================
set -euo pipefail

BACKUP_PATH="${1:?Usage: $0 <backup_dir>}"

if [ ! -f "${BACKUP_PATH}/database.dump" ]; then
  echo "ERROR: ${BACKUP_PATH}/database.dump not found"
  exit 1
fi

echo "=== IVAP Restore from ${BACKUP_PATH} ==="
echo "⚠  This will OVERWRITE the current database. Press Ctrl+C to abort."
read -r -p "Continue? [y/N] " confirm
if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
  echo "Aborted."
  exit 0
fi

# 1. Restore database
echo "[1/2] Restoring PostgreSQL..."
docker compose exec -T postgres pg_restore \
  -U "${POSTGRES_USER:-ai_vision_user}" \
  -d "${POSTGRES_DB:-ai_vision_db}" \
  --clean --if-exists \
  < "${BACKUP_PATH}/database.dump"
echo "      → Database restored"

# 2. Restore media volumes
echo "[2/2] Restoring media volumes..."
for vol in snapshots clips models; do
  archive="${BACKUP_PATH}/${vol}.tar.gz"
  if [ -f "$archive" ]; then
    target_path="/app/${vol}"
    [ "$vol" = "models" ] && target_path="/app/models_store"
    echo "      → Restoring ${vol}..."
    gunzip -c "$archive" | docker compose cp - "worker:${target_path}" 2>/dev/null || echo "      ⚠ Could not restore ${vol}"
  fi
done

echo ""
echo "=== Restore complete ==="
echo "Restart services: docker compose restart api worker"
