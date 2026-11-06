#!/usr/bin/env bash
# TensorRT engine build stub for Triton YOLO / InsightFace.
# CI / laptops without matching GPU: always use --dry-run (default).
#
#   ./scripts/build-tensorrt-engine.sh --dry-run
#   ./scripts/build-tensorrt-engine.sh --onnx triton/model_repository/yolov8/1/model.onnx --execute
#
# Notes: triton/scripts/tensorrt-notes.md
set -euo pipefail

DRY_RUN=1
ONNX=""
OUT=""
WORKDIR="$(cd "$(dirname "$0")/.." && pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --execute) DRY_RUN=0; shift ;;
    --onnx) ONNX="${2:?}"; shift 2 ;;
    --out) OUT="${2:?}"; shift 2 ;;
    -h|--help)
      sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

ONNX="${ONNX:-$WORKDIR/triton/model_repository/yolov8/1/model.onnx}"
OUT="${OUT:-$WORKDIR/triton/model_repository/yolov8/1/model.plan}"

echo "=== TensorRT engine stub ==="
echo "onnx=$ONNX"
echo "out=$OUT"
echo "Expected host: same GPU arch as production (e.g. sm_89 / sm_120 Blackwell)."
echo "Typical command inside nvcr.io/nvidia/tensorrt or tritonserver image:"
echo "  trtexec --onnx=\$ONNX --saveEngine=\$OUT --fp16 --memPoolSize=workspace:4096"
echo "Then point config.pbtxt platform to tensorrt_plan (see tensorrt-notes.md)."

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo
  echo "DRY-RUN: engine not built (no GPU required)."
  if [[ -f "$ONNX" ]]; then
    echo "ONNX present: $ONNX"
  else
    echo "ONNX not present yet (export first) — OK for dry-run."
  fi
  exit 0
fi

if [[ ! -f "$ONNX" ]]; then
  echo "error: ONNX not found: $ONNX" >&2
  exit 1
fi

if ! command -v trtexec >/dev/null 2>&1; then
  echo "error: trtexec not on PATH — run inside a TensorRT/Triton container" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
trtexec --onnx="$ONNX" --saveEngine="$OUT" --fp16
echo "Wrote $OUT"
