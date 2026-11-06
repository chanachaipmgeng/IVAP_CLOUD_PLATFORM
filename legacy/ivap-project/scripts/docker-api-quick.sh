#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.api-dev.yml)
if [[ "${IVAP_DOCKER_SLIM:-}" == "1" ]]; then
  COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.slim.yml -f docker-compose.api-dev.yml)
fi

if [[ "${1:-}" == "-Build" ]]; then
  echo "Building api image (after pyproject / Dockerfile / requirements changes)..."
  docker compose "${COMPOSE_FILES[@]}" build api
  shift || true
fi

echo "Starting api without rebuild — IVAP_SERVICE is bind-mounted with uvicorn --reload"
if ! docker compose "${COMPOSE_FILES[@]}" up -d api --no-build; then
  echo "No image yet or compose failed — first run: $0 -Build" >&2
  exit 1
fi
