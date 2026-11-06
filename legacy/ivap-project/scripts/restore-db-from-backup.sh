#!/usr/bin/env bash
# Restore IVAP database from a PostgreSQL dump (e.g. backup_data.sql) on Linux server.
#
# Usage:
#   ./scripts/restore-db-from-backup.sh [path/to/backup_data.sql]
#   ./scripts/restore-db-from-backup.sh /opt/ivap/backup_data.sql
#
# Reads DB_USER, DB_NAME, DB_PASSWORD from .env.prod (or .env) in project root.
# Requires: container ivap_db running (docker compose up -d).
#
# After restore, if login fails (401), reset admin password in api container:
#   docker compose -f docker-compose.prod.yml --env-file .env.prod exec api \
#     python -m scripts.reset_admin_password_after_restore --username admin --password Admin@123

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKUP_FILE="${1:-$PROJECT_ROOT/backup_data.sql}"

# Load DB_* from .env.prod or .env
DB_USER="${DB_USER:-ivap_user}"
DB_NAME="${DB_NAME:-ivap_prod}"
DB_PASSWORD=""
for envfile in .env.prod .env; do
  if [ -f "$PROJECT_ROOT/$envfile" ]; then
    while IFS= read -r line; do
      case "$line" in
        DB_USER=*) DB_USER="${line#*=}";;
        DB_NAME=*) DB_NAME="${line#*=}";;
        DB_PASSWORD=*) DB_PASSWORD="${line#*=}";;
      esac
    done < <(grep -E '^(DB_USER|DB_NAME|DB_PASSWORD)=' "$PROJECT_ROOT/$envfile" 2>/dev/null || true)
    break
  fi
done

if [ -z "$DB_PASSWORD" ]; then
  echo "Error: DB_PASSWORD not set. Set it in .env.prod or environment."
  exit 1
fi
# Escape single quotes for use in psql -c "..." (postgres uses '' for one ')
DB_PASSWORD_PG="${DB_PASSWORD//\'/\'\'}"

if [ ! -f "$BACKUP_FILE" ]; then
  echo "Error: Backup file not found: $BACKUP_FILE"
  exit 1
fi

CONTAINER="ivap_db"
if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
  echo "Error: Container '$CONTAINER' is not running. Start stack first:"
  echo "  docker compose -f docker-compose.prod.yml --env-file .env.prod up -d"
  exit 1
fi

# Strip \restrict and \unrestrict (not valid psql commands); fix FOR ROLE if present
TMP_SQL="$(mktemp)"
trap 'rm -f "$TMP_SQL"' EXIT
grep -v '^[[:space:]]*\\restrict[[:space:]]' "$BACKUP_FILE" | \
  grep -v '^[[:space:]]*\\unrestrict[[:space:]]' | \
  sed "s/FOR ROLE postgres/FOR ROLE $DB_USER/g" > "$TMP_SQL"

echo "Recreating database '$DB_NAME'..."
# Use postgres superuser if we have its password (from init); else use DB_USER
if docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d postgres -tAc "SELECT 1" 2>/dev/null | grep -q 1; then
  USE_POSTGRES=1
else
  USE_POSTGRES=0
fi

if [ "$USE_POSTGRES" = 1 ]; then
  # Ensure role exists and set password
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
    "DO \$\$ BEGIN CREATE ROLE $DB_USER WITH LOGIN PASSWORD '$DB_PASSWORD_PG'; EXCEPTION WHEN duplicate_object THEN NULL; END \$\$;"
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
    "ALTER ROLE $DB_USER PASSWORD '$DB_PASSWORD_PG';" 2>/dev/null || true
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
    "DROP DATABASE IF EXISTS \"$DB_NAME\";"
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE \"$DB_NAME\" OWNER $DB_USER;"
  RESTORE_USER="postgres"
else
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 -c \
    "DROP DATABASE IF EXISTS \"$DB_NAME\";"
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE \"$DB_NAME\" OWNER $DB_USER;"
  RESTORE_USER="$DB_USER"
fi

echo "Restoring from backup (this may take a minute)..."
docker exec -i -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U "$RESTORE_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 < "$TMP_SQL"

# If we restored as postgres, set ivap_user password so API can connect
if [ "$USE_POSTGRES" = 1 ]; then
  docker exec -e PGPASSWORD="$DB_PASSWORD_PG" "$CONTAINER" psql -U postgres -d "$DB_NAME" -v ON_ERROR_STOP=1 -c \
    "ALTER ROLE $DB_USER PASSWORD '$DB_PASSWORD_PG';" 2>/dev/null || true
fi

echo "Restore completed. Restart API if needed: docker compose -f docker-compose.prod.yml --env-file .env.prod restart api"
