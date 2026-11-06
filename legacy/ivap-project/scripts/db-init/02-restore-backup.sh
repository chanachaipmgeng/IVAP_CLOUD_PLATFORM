#!/bin/sh
# Restore backup_data.sql (ลบบรรทัด \restrict และ \unrestrict ที่ psql ไม่รู้จัก)
# รันหลัง 01-create-ivap-user.sh
set -e
BACKUP_FILE="/tmp/backup_data.sql"
if [ ! -f "$BACKUP_FILE" ]; then
  echo "No backup_data.sql found, skipping restore."
  exit 0
fi
echo "Restoring backup_data.sql (stripping \\restrict/\\unrestrict)..."
sed -e '/^[[:space:]]*\\restrict[[:space:]]/d' -e '/^[[:space:]]*\\unrestrict[[:space:]]/d' "$BACKUP_FILE" \
  | psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f - >/dev/null
echo "Backup restore done."
