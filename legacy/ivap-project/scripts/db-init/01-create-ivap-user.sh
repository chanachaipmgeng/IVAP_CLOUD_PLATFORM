#!/bin/sh
# สร้าง role ivap_user สำหรับ backup_data.sql (ทุกตารางเป็น OWNER ivap_user)
# รันเมื่อมี backup_data.sql ใน init เท่านั้น
# หมายเหตุ: ถ้ารหัสผ่านมีอักขระ ' ใช้รหัสผ่านอื่นหรือรัน ALTER ROLE ivap_user PASSWORD '...' หลังเริ่ม container
set -e
if [ -z "$DB_PASSWORD" ]; then
  echo "Skipping ivap_user creation (DB_PASSWORD not set)."
  exit 0
fi
# หลีกเลี่ยง single quote ในรหัสผ่านสำหรับ SQL
SAFE_PASS=$(echo "$DB_PASSWORD" | sed "s/'/''/g")
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
  DO \$\$
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ivap_user') THEN
      CREATE ROLE ivap_user WITH LOGIN PASSWORD '$SAFE_PASS';
    END IF;
    GRANT ALL PRIVILEGES ON DATABASE $POSTGRES_DB TO ivap_user;
    GRANT ALL ON SCHEMA public TO ivap_user;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO ivap_user;
  END
  \$\$;
EOSQL
echo "ivap_user ready."
