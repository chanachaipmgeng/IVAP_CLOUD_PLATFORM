# Triton as the default YOLO path

Goal: when Triton is healthy, registered YOLO weights run on the server (gRPC),
not in-process Ultralytics — without requiring a GPU in CI.

## Env flags

| Variable | Default | Meaning |
|----------|---------|---------|
| `INFERENCE_BACKEND` | `local` | Set `triton` to prefer Triton for eligible YOLO + InsightFace recognition |
| `TRITON_URL` | `triton:8001` | gRPC endpoint |
| `TRITON_YOLO_WEIGHT` | `yolov8n.pt` | Basename allowlist — **comma-separated** for multiple registered weights |

Routing logic: `worker/triton_client.yolo_eligible` — tracking stays local; weights
outside the allowlist stay local (avoids evaluating PPE `.pt` against the wrong ONNX).

Helm data overlay example: `deploy/helm/ivap/values-ha-data.yaml`.

## Make Triton the default (compose)

```bash
# 1) Export ONNX into triton/model_repository (needs worker image; GPU optional for export)
./scripts/enable-triton-yolo.sh --dry-run
./scripts/enable-triton-yolo.sh --weights yolov8n.pt

# 2) .env (repo root)
INFERENCE_BACKEND=triton
TRITON_YOLO_WEIGHT=yolov8n.pt
# TRITON_YOLO_WEIGHT=yolov8n.pt,ivap_th_ppe_core_v1.pt   # after each weight is exported

# 3) Start Triton + restart worker
docker compose --profile triton up -d triton
docker compose up -d worker
```

PowerShell: `.\scripts\enable-triton-yolo.ps1 -DryRun`

## Multi-weight notes

- Triton repository still uses the `yolov8` model name by default (`config.pbtxt`).
- Expanding `TRITON_YOLO_WEIGHT` only expands the **client allowlist**. Each
  additional weight must be exported to a matching model directory (or share the
  same ONNX if architecture/classes are identical — rare for PPE customs).
- Prefer one Triton model per distinct weight; update `export_to_triton.py` /
  repository layout before listing that basename in the env.

## TensorRT (optional acceleration)

See `scripts/build-tensorrt-engine.sh --dry-run` and
`triton/scripts/tensorrt-notes.md`. Building engines needs a GPU host matching
prod (sm_XX); **CI must not** invoke a real build — dry-run / docs only.

## Validation without GPU

```bash
# Unit tests (SQLite / FakeRedis) — no Triton server required
cd backend && pytest tests/test_triton_yolo_routing.py -q

# Script dry-runs
./scripts/enable-triton-yolo.sh --dry-run
./scripts/build-tensorrt-engine.sh --dry-run
```
