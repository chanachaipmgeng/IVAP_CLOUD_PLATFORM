#!/bin/bash
# Runs once on first postgres volume init (docker-entrypoint-initdb.d).
#
# Creates the RUNTIME role the API/worker connect as. It is a non-superuser
# member of the bootstrap/owner role, so:
#   * object privileges + DDL (events partition maintenance) keep working
#     through role inheritance, and
#   * FORCE row-level security (migration 042) actually applies — the
#     bootstrap user itself is a superuser and would bypass RLS entirely.
# Migrations (db-init service) still run as the owner role.
set -euo pipefail

APP_ROLE="${APP_DB_USER:-ivap_app}"
APP_PASSWORD="${APP_DB_PASSWORD:-$POSTGRES_PASSWORD}"

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<-EOSQL
  DO \$\$
  BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${APP_ROLE}') THEN
      CREATE ROLE "${APP_ROLE}" LOGIN PASSWORD '${APP_PASSWORD}' IN ROLE "${POSTGRES_USER}";
    END IF;
  END
  \$\$;
EOSQL
echo "postgres-init: runtime role '${APP_ROLE}' ready"
