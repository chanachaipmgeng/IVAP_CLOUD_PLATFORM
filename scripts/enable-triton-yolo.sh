#!/usr/bin/env bash
# Enable Triton as the default YOLO path for registered weights.
# Default: --dry-run (prints steps; no docker / no GPU required).
#
#   ./scripts/enable-triton-yolo.sh --dry-run
#   ./scripts/enable-triton-yolo.sh --weights yolov8n.pt --apply-env
#
# Docs: docs/triton-default-path.md
set -euo pipefail

DRY_RUN=1
WEIGHTS="yolov8n.pt"
APPLY_ENV=0
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --execute) DRY_RUN=0; shift ;;
    --weights) WEIGHTS="${2:?}"; shift 2 ;;
    --apply-env) APPLY_ENV=1; shift ;;
    -h|--help)
      sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

echo "=== enable Triton YOLO — weights=$WEIGHTS dry_run=$DRY_RUN ==="
echo "1. Ensure triton/model_repository/yolov8/config.pbtxt exists"
echo "2. Export ONNX via worker:"
echo "   docker compose exec worker python -m scripts.export_to_triton --yolo-weight <path> --output /tmp/model_repository"
echo "3. Set env:"
echo "   INFERENCE_BACKEND=triton"
echo "   TRITON_YOLO_WEIGHT=$WEIGHTS"
echo "4. docker compose --profile triton up -d triton && docker compose up -d worker"
echo "5. Check logs for yolov8 READY + metrics ai_vision_triton_*"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo
  echo "DRY-RUN: no containers touched, .env unchanged."
  exit 0
fi

if [[ "$APPLY_ENV" -eq 1 ]]; then
  ENV_FILE="$ROOT/.env"
  touch "$ENV_FILE"
  for key_val in "INFERENCE_BACKEND=triton" "TRITON_YOLO_WEIGHT=$WEIGHTS"; do
    key="${key_val%%=*}"
    if grep -q "^${key}=" "$ENV_FILE" 2>/dev/null; then
      # portable-ish in-place replace
      tmp="$(mktemp)"
      sed "s|^${key}=.*|${key_val}|" "$ENV_FILE" > "$tmp" && mv "$tmp" "$ENV_FILE"
    else
      printf '%s\n' "$key_val" >> "$ENV_FILE"
    fi
  done
  echo "Updated $ENV_FILE"
fi

echo "Starting Triton profile (requires Docker; GPU recommended for server)..."
docker compose --profile triton up -d triton
docker compose up -d worker
echo "Done. Verify: docker logs \$(docker compose ps -q triton)"
