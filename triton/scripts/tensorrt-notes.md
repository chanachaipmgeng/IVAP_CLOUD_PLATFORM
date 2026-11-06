# TensorRT engines for the IVAP Triton repository

ONNX models under `triton/model_repository/*/1/model.onnx` are the portable
baseline. TensorRT (`.plan`) can cut latency on a fixed GPU SKU.

## When to use

- Production worker + Triton share the **same** GPU architecture.
- You can rebuild engines on driver / TensorRT version bumps.
- CI stays on ONNX — never require `trtexec` in GitHub Actions.

## Stub workflow

```bash
./scripts/build-tensorrt-engine.sh --dry-run
# On a GPU box matching prod:
./scripts/build-tensorrt-engine.sh --execute \
  --onnx triton/model_repository/yolov8/1/model.onnx \
  --out  triton/model_repository/yolov8/1/model.plan
```

Update `yolov8/config.pbtxt`:

```text
platform: "tensorrt_plan"
default_model_filename: "model.plan"
```

Keep the ONNX file in git/artifacts as fallback; engines are host-specific and
usually **not** committed.

## InsightFace

Same pattern for `insightface/1/model.onnx` → `model.plan` after validating
dynamic batch dims (see `export_to_triton.py` output-patch notes).
