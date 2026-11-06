"""Export YOLO + InsightFace ของระบบเป็น ONNX สำหรับ Triton Inference Server.

Usage:
    python -m scripts.export_to_triton --output /path/to/triton/model_repository

ขั้นตอน:
1. หา weight YOLO เริ่มต้น (เช่น yolov8n.pt) → export เป็น `model.onnx` ใน
   ``yolov8/1/model.onnx`` ภายใต้ ``--output``.
2. หา InsightFace recognition model (buffalo_l/w600k_r50.onnx — ในแคช ~/.insightface)
   → copy ไป ``insightface/1/model.onnx``.

ไฟล์ ``config.pbtxt`` ของทั้งสองโมเดลสร้างไว้แล้วในรีโป — สคริปต์นี้แค่ตวงน้ำหนัก.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def export_yolo(weight: str | None, target_dir: Path) -> bool:
    try:
        from ultralytics import YOLO  # type: ignore
    except Exception:
        logger.error("ultralytics not installed — run this on the worker image")
        return False

    weight_path = weight or "yolov8n.pt"
    if not os.path.exists(weight_path):
        logger.warning("YOLO weight not found: %s — skip", weight_path)
        return False

    logger.info("Exporting YOLO %s → ONNX (imgsz=640, dynamic=True)", weight_path)
    model = YOLO(weight_path)
    exported = model.export(format="onnx", imgsz=640, dynamic=True, opset=17)
    if not exported:
        logger.error("YOLO export failed")
        return False

    target = target_dir / "1" / "model.onnx"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(exported, target)
    logger.info("YOLO ONNX saved to %s", target)
    return True


def export_insightface(target_dir: Path) -> bool:
    # InsightFace bundle อยู่ที่ ~/.insightface/models/buffalo_l/w600k_r50.onnx (recognition)
    home = Path(os.environ.get("HOME", "/root"))
    candidates = [
        home / ".insightface" / "models" / "buffalo_l" / "w600k_r50.onnx",
        Path("/app/.insightface/models/buffalo_l/w600k_r50.onnx"),
    ]
    src: Path | None = None
    for c in candidates:
        if c.exists():
            src = c
            break

    if src is None:
        logger.warning(
            "InsightFace recognition model not found in cache — skip. "
            "Run a face enroll once on the worker to populate ~/.insightface."
        )
        return False

    target = target_dir / "1" / "model.onnx"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target)
    _make_output_batch_dynamic(target)
    logger.info("InsightFace recognition ONNX saved to %s (from %s)", target, src)
    return True


def _make_output_batch_dynamic(onnx_path: Path) -> None:
    """w600k_r50.onnx ประกาศ output shape ตายตัว [1, 512] ทั้งที่ input เป็น dynamic batch.

    Triton (max_batch_size > 0) ไม่ยอมโหลดโมเดลที่ output dim แรกไม่ใช่ -1 —
    patch ให้ dim แรกเป็น dynamic ก่อนวางลง model_repository.
    """
    try:
        import onnx  # type: ignore
    except Exception:
        logger.warning(
            "onnx not installed — skip output batch-dim patch (Triton may reject the model)"
        )
        return
    model = onnx.load(str(onnx_path))
    dims = model.graph.output[0].type.tensor_type.shape.dim
    if dims and dims[0].dim_value == 1:
        dims[0].ClearField("dim_value")
        dims[0].dim_param = "batch"
        onnx.save(model, str(onnx_path))
        logger.info("Patched output batch dim to dynamic: %s", onnx_path)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        required=True,
        help="โฟลเดอร์ triton/model_repository (จะมี yolov8/ + insightface/ อยู่แล้ว)",
    )
    parser.add_argument("--yolo-weight", default=None, help="path .pt ของ YOLO")
    args = parser.parse_args()

    root = Path(args.output)
    if not (root / "yolov8" / "config.pbtxt").exists():
        logger.error("%s ไม่ใช่ triton model_repository — หา config.pbtxt ไม่เจอ", root)
        return 1

    ok_yolo = export_yolo(args.yolo_weight, root / "yolov8")
    ok_face = export_insightface(root / "insightface")

    if ok_yolo or ok_face:
        logger.info(
            "Done. เริ่ม Triton ด้วย:\n"
            "  docker compose --profile triton up -d triton\n"
            "  INFERENCE_BACKEND=triton docker compose up -d worker"
        )
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
