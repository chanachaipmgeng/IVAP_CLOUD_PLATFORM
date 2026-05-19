#!/usr/bin/env bash
# ============================================================
# IVAP Cloud Platform — Backup Script
# Usage: ./scripts/backup.sh [output_dir]
# Backs up PostgreSQL database and media volumes
# ============================================================
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_PATH="${BACKUP_DIR}/${TIMESTAMP}"

COMPOSE_PROJECT=$(docker compose config --format json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('name','ai_vision'))" 2>/dev/null || echo "ai_vision")

echo "=== IVAP Backup — ${TIMESTAMP} ==="
mkdir -p "${BACKUP_PATH}"

# 1. PostgreSQL dump
echo "[1/4] Dumping PostgreSQL..."
docker compose exec -T postgres pg_dump \
  -U "${POSTGRES_USER:-ai_vision_user}" \
  -d "${POSTGRES_DB:-ai_vision_db}" \
  --format=custom \
  > "${BACKUP_PATH}/database.dump"
echo "      → database.dump ($(du -h "${BACKUP_PATH}/database.dump" | cut -f1))"

# 2. Snapshots
echo "[2/4] Archiving snapshots..."
docker compose cp worker:/app/snapshots - 2>/dev/null | gzip > "${BACKUP_PATH}/snapshots.tar.gz" || echo "      ⚠ No snapshots volume"

# 3. Clips
echo "[3/4] Archiving clips..."
docker compose cp worker:/app/clips - 2>/dev/null | gzip > "${BACKUP_PATH}/clips.tar.gz" || echo "      ⚠ No clips volume"

# 4. AI Models
echo "[4/4] Archiving AI models..."
docker compose cp worker:/app/models_store - 2>/dev/null | gzip > "${BACKUP_PATH}/models.tar.gz" || echo "      ⚠ No models volume"

echo ""
echo "=== Backup complete: ${BACKUP_PATH} ==="
ls -lh "${BACKUP_PATH}/"
echo ""
echo "To restore: ./scripts/restore.sh ${BACKUP_PATH}"
