#!/bin/sh
# เริ่มใหม่หมดเลย: ลบ stack IVAP แล้วรัน Docker ใหม่ (DB ใน Docker = pgvector/vector-512)
# ใช้: ./scripts/fresh-start-docker.sh   หรือ   ./scripts/fresh-start-docker.sh .env.prod
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"
ENV_FILE="${1:-.env.local}"
if [ ! -f "$ENV_FILE" ]; then
  echo "Env file not found: $ENV_FILE. Create it with DB_PASSWORD, SECRET_KEY, DB_USER=ivap_user, DB_NAME=ivap_dev"
  exit 1
fi
echo "Using env file: $ENV_FILE"
echo "Step 1: Stopping and removing containers, networks, volumes..."
docker compose -f docker-compose.prod.yml --env-file "$ENV_FILE" down -v
echo "Step 2: (Optional) Removing IVAP images to force full rebuild..."
docker rmi ivap_api:latest ivap_web:latest ivap_ai:latest 2>/dev/null || true
docker image prune -f 2>/dev/null || true
echo "Step 3: Fixing db-init scripts (LF line endings, executable)..."
# ลบ \r (CRLF) ถ้าไฟล์มาจาก Windows — ป้องกัน "cannot execute: required file not found"
for f in scripts/db-init/*.sh; do [ -f "$f" ] && sed -i 's/\r$//' "$f"; done
chmod +x scripts/db-init/*.sh 2>/dev/null || true
echo "Step 4: Starting fresh stack (DB in Docker with pgvector + backup_data.sql)..."
docker compose -f docker-compose.prod.yml --env-file "$ENV_FILE" up -d --build
echo "Done. Check: docker compose -f docker-compose.prod.yml --env-file $ENV_FILE ps"
echo "Then open http://localhost (or your server IP)."
