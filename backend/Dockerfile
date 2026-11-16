# syntax=docker/dockerfile:1
FROM python:3.15-slim AS base

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev libgomp1 && \
    rm -rf /var/lib/apt/lists/*

# INSTALL_OTEL=1 (default) bakes the OpenTelemetry tracing deps into the image so
# OTEL_ENABLED=true works out of the box. Build with --build-arg INSTALL_OTEL=0
# for a leaner image when tracing is never used.
ARG INSTALL_OTEL=1
COPY requirements.txt requirements.otel.txt ./
RUN pip install --no-cache-dir -r requirements.txt && \
    if [ "$INSTALL_OTEL" = "1" ]; then pip install --no-cache-dir -r requirements.otel.txt; fi

FROM python:3.15-slim AS production

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 libgomp1 gosu && \
    rm -rf /var/lib/apt/lists/* && \
    addgroup --system --gid 10001 appgroup && \
    adduser --system --ingroup appgroup --uid 10001 appuser

COPY --from=base /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=base /usr/local/bin /usr/local/bin

COPY . .

# BuildKit heredoc: literal $@ in file (no printf/escape issues on Windows builders).
RUN cat <<'EOT' > /docker-entrypoint-api.sh
#!/bin/sh
set -e
mkdir -p /app/snapshots/face_enroll_pending /app/clips /app/playground/pending /app/datasets /app/floor_plans /app/camera_previews /app/camera_streams /app/model_artifacts /app/exports /app/company_logos /app/tenant_sounds
chown -R appuser:appgroup /app/snapshots /app/clips /app/playground /app/datasets /app/floor_plans /app/camera_previews /app/camera_streams /app/model_artifacts /app/exports /app/company_logos /app/tenant_sounds 2>/dev/null || true
echo "=== Alembic: upgrade head (idempotent) ==="
gosu appuser alembic upgrade head
echo "=== RBAC backfill (idempotent) ==="
gosu appuser python -m scripts.backfill_rbac || true
exec gosu appuser "$@"
EOT
RUN sed -i 's/\r$//' /docker-entrypoint-api.sh && chmod +x /docker-entrypoint-api.sh

USER root

EXPOSE 8000

ENTRYPOINT ["/bin/sh", "/docker-entrypoint-api.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
