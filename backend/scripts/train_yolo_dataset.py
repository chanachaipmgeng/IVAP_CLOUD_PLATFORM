"""
เทรน Ultralytics YOLO จากชุดข้อมูลบนดิสก์โดยตรง (ไม่ผ่าน API / Redis / training-worker)

ต้องติดตั้ง ultralytics + torch ใน environment เดียวกับ backend (ดู requirements.txt)

การใช้งาน (จากโฟลเดอร์ backend):

  python -m scripts.train_yolo_dataset --data path/to/data.yaml

หรือชี้โฟลเดอร์ที่มี data.yaml อยู่ข้างใน:

  python -m scripts.train_yolo_dataset --dataset "path/to/yolo_dataset_folder"

ถ้า data.yaml เป็นแบบ Roboflow (train: ../train/...) ให้ใส่ --fix-paths
เพื่อสร้างไฟล์ yaml ชั่วคราวที่ path สัมพันธ์กับโฟลเดอร์ชุดข้อมูล

ตัวอย่าง (โปรเจกต์นี้):

  python -m scripts.train_yolo_dataset \\
    --dataset "../dataset/Mask Wearing.v19-updated_raw-images.yolov8" \\
    --fix-paths --model yolov8n.pt --epochs 50 --device cpu
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path


def _find_data_yaml(root: Path) -> Path | None:
    root = root.resolve()
    if not root.is_dir():
        return None
    for dirpath, _, filenames in os.walk(root):
        if "__MACOSX" in dirpath.replace("\\", "/"):
            continue
        if "data.yaml" in filenames:
            return Path(dirpath) / "data.yaml"
    return None


def _normalize_roboflow_yaml_text(text: str) -> str:
    """แก้ path แบบ Roboflow (../train/ → train/) ให้สัมพันธ์กับโฟลเดอร์ที่มี data.yaml"""
    pattern_repls = [
        (re.compile(r"^train:\s*\.\./train/", re.MULTILINE), "train: train/"),
        (re.compile(r"^val:\s*\.\./valid/", re.MULTILINE), "val: valid/"),
        (re.compile(r"^val:\s*\.\./val/", re.MULTILINE), "val: valid/"),
        (re.compile(r"^test:\s*\.\./test/", re.MULTILINE), "test: test/"),
    ]
    new = text
    for rx, repl in pattern_repls:
        new = rx.sub(repl, new)
    return new


def _resolve_data_yaml(args: argparse.Namespace) -> tuple[Path, Path | None]:
    """
    คืน (path ที่ใช้กับ YOLO, path ไฟล์ชั่วคราวถ้ามี — ต้องลบท้าย main)
    """
    if args.data:
        p = Path(args.data).expanduser().resolve()
        if p.is_dir():
            found = _find_data_yaml(p)
            if not found:
                sys.exit(f"ไม่พบ data.yaml ใต้ {p}")
            p = found
        if not p.is_file():
            sys.exit(f"ไม่พบไฟล์: {p}")
        yaml_path = p
    elif args.dataset:
        root = Path(args.dataset).expanduser().resolve()
        found = _find_data_yaml(root)
        if not found:
            sys.exit(f"ไม่พบ data.yaml ใต้ {root}")
        yaml_path = found
    else:
        sys.exit("ต้องระบุ --data หรือ --dataset")

    tmp: Path | None = None
    text = yaml_path.read_text(encoding="utf-8")
    if args.fix_paths:
        fixed = _normalize_roboflow_yaml_text(text)
        if fixed != text:
            fd, tmp_name = tempfile.mkstemp(
                suffix="_data.yaml", prefix="yolo_train_", text=True
            )
            os.close(fd)
            tmp = Path(tmp_name)
            tmp.write_text(fixed, encoding="utf-8")
            return tmp, tmp
    return yaml_path, tmp


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train YOLO from a local YOLO-format dataset (data.yaml)."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--data",
        metavar="PATH",
        help="path ถึง data.yaml หรือโฟลเดอร์ที่มี data.yaml",
    )
    src.add_argument(
        "--dataset",
        metavar="DIR",
        help="โฟลเดอร์รากของชุดข้อมูล YOLO (ค้นหา data.yaml อัตโนมัติ)",
    )
    parser.add_argument(
        "--fix-paths",
        action="store_true",
        help="แก้บรรทัด train/val/test แบบ ../train/ เป็น train/ (Roboflow export) ลงไฟล์ yaml ชั่วคราว",
    )
    parser.add_argument("--model", default="yolov8n.pt", help="น้ำหนักฐาน เช่น yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument(
        "--device",
        default="",
        help="ว่าง = ให้ Ultralytics เลือก; หรือ cpu, 0, cuda:0",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="DataLoader workers (ค่าเริ่มต้น 0 เหมาะกับ Docker / shm เล็ก)",
    )
    parser.add_argument("--patience", type=int, default=50)
    parser.add_argument(
        "--project",
        default="runs/train_cli",
        help="โฟลเดอร์โปรเจกต์สำหรับบันทึก run (weights, logs)",
    )
    parser.add_argument("--name", default="exp", help="ชื่อ run ใต้ project")
    parser.add_argument(
        "--plots",
        action="store_true",
        help="เปิด plots (ค่าเริ่มต้นปิด เหมาะกับ headless)",
    )
    args = parser.parse_args()

    yaml_for_train, tmp_file = _resolve_data_yaml(args)
    data_str = str(yaml_for_train)

    try:
        from ultralytics import YOLO

        model = YOLO(args.model)
        train_kw: dict = {
            "data": data_str,
            "epochs": args.epochs,
            "batch": args.batch,
            "imgsz": args.imgsz,
            "workers": args.workers,
            "patience": args.patience,
            "project": str(Path(args.project).expanduser().resolve()),
            "name": args.name,
            "exist_ok": True,
            "verbose": True,
            "plots": args.plots,
        }
        if args.device:
            train_kw["device"] = args.device

        print(f"[train_yolo_dataset] data={data_str}", flush=True)
        model.train(**train_kw)

        best = getattr(getattr(model, "trainer", None), "best", None)
        proj = Path(train_kw["project"]) / args.name
        fallback = proj / "weights" / "best.pt"
        if not best or not Path(best).is_file():
            best = str(fallback) if fallback.is_file() else None
        if best and Path(best).is_file():
            print(f"[train_yolo_dataset] best weights: {best}", flush=True)
        else:
            last = proj / "weights" / "last.pt"
            if last.is_file():
                print(f"[train_yolo_dataset] last weights: {last}", flush=True)
            else:
                print(
                    "[train_yolo_dataset] ไม่พบ best.pt / last.pt — ตรวจสอบ log ด้านบน",
                    flush=True,
                )
    finally:
        if tmp_file is not None and tmp_file.is_file():
            try:
                tmp_file.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    main()
