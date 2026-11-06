"""
Bootstrap น้ำหนักแพลตฟอร์ม SaaS PPE ในโฟลเดอร์ models/ (mount เป็น /app/models_store)

จากโฟลเดอร์ backend:

  python -m scripts.bootstrap_ppe_models
  python -m scripts.bootstrap_ppe_models --check-only
  python -m scripts.bootstrap_ppe_models --install-ppe-core path/to/best.pt

ใน Docker (เขียนลง ./models บนโฮสต์):

  docker compose exec api python -m scripts.bootstrap_ppe_models
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

from app.core.platform_models import (
    IVAP_TH_PPE_CORE_PATH,
    PLATFORM_MODEL_CATALOG,
    YOLOV8N_PATH,
)

YOLOV8N_DOWNLOAD_URL = (
    "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"
)
YOLOV8N_FILENAME = "yolov8n.pt"
PPE_CORE_FILENAME = "ivap_th_ppe_core_v1.pt"


def _repo_models_dir() -> Path:
    return (Path(__file__).resolve().parents[2] / "models").resolve()


def resolve_models_dir(cli: str | None) -> Path:
    if cli:
        return Path(cli).expanduser().resolve()
    env = os.environ.get("MODELS_DIR", "").strip()
    if env:
        p = Path(env).expanduser()
        if p.is_dir():
            return p.resolve()
    try:
        from app.core.config import get_settings

        configured = Path(get_settings().MODELS_DIR)
        if configured.is_dir():
            return configured.resolve()
    except Exception:
        pass
    return _repo_models_dir()


def _container_path_for_host_file(models_dir: Path, filename: str) -> str:
    """Path ที่ worker/API ใช้ใน DB เมื่อ mount ./models → /app/models_store."""
    return f"/app/models_store/{filename}"


def download_yolov8n(dest: Path, *, force: bool = False) -> bool:
    if dest.is_file() and not force:
        print(f"[skip] {dest.name} มีอยู่แล้ว ({dest.stat().st_size:,} bytes)")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"[download] {YOLOV8N_DOWNLOAD_URL} → {dest}")
    try:
        with urllib.request.urlopen(YOLOV8N_DOWNLOAD_URL, timeout=120) as resp:
            data = resp.read()
    except urllib.error.URLError as exc:
        print(f"[fail] ดาวน์โหลด yolov8n ไม่สำเร็จ: {exc}", file=sys.stderr)
        return False
    dest.write_bytes(data)
    print(f"[ok] {dest.name} ({dest.stat().st_size:,} bytes)")
    return True


def install_ppe_core(src: Path, models_dir: Path, *, force: bool = False) -> Path:
    if not src.is_file():
        raise SystemExit(f"ไม่พบไฟล์: {src}")
    dest = models_dir / PPE_CORE_FILENAME
    if dest.is_file() and not force:
        print(f"[skip] {dest.name} มีอยู่แล้ว — ใช้ --force เพื่อทับ")
        return dest
    models_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    print(f"[ok] คัดลอก {src.name} → {dest}")
    return dest


def check_catalog(models_dir: Path) -> list[tuple[str, bool, str]]:
    rows: list[tuple[str, bool, str]] = []
    for entry in PLATFORM_MODEL_CATALOG:
        name = Path(entry["file_path"]).name
        local = models_dir / name
        ok = local.is_file() and local.stat().st_size > 0
        rows.append((entry["key"], ok, str(local)))
    return rows


def print_status(models_dir: Path) -> int:
    print(f"\n=== Platform weights ({models_dir}) ===\n")
    missing = 0
    for key, ok, path in check_catalog(models_dir):
        mark = "OK " if ok else "MISS"
        if not ok:
            missing += 1
        print(f"  [{mark}] {key}: {path}")
    print()
    if missing:
        print("ขั้นถัดไป:")
        if not (models_dir / YOLOV8N_FILENAME).is_file():
            print("  • รัน bootstrap โดยไม่ใส่ --check-only เพื่อดาวน์โหลด yolov8n.pt")
        if not (models_dir / PPE_CORE_FILENAME).is_file():
            print("  • เทรน dataset th-ppe-core-v1 → Promote ใน AI Studio")
            print(
                "  • แล้ว: python -m scripts.bootstrap_ppe_models --install-ppe-core <best.pt>"
            )
            print("  • จากนั้น: python -m scripts.sync_platform_models")
        return 1
    print("น้ำหนักครบ — ตรวจ health: GET /api/v1/superadmin/platform-models/health")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bootstrap SaaS PPE platform .pt files"
    )
    parser.add_argument(
        "--models-dir",
        help="โฟลเดอร์ปลายทาง (default: repo/models หรือ MODELS_DIR ถ้าเป็น path จริง)",
    )
    parser.add_argument(
        "--check-only", action="store_true", help="ตรวจไฟล์เท่านั้น ไม่ดาวน์โหลด"
    )
    parser.add_argument("--force", action="store_true", help="ทับไฟล์ที่มีอยู่")
    parser.add_argument(
        "--install-ppe-core",
        metavar="PATH",
        help=f"คัดลอก best.pt เป็น {PPE_CORE_FILENAME}",
    )
    args = parser.parse_args()

    models_dir = resolve_models_dir(args.models_dir)
    print(f"models_dir: {models_dir}")
    print(f"catalog paths: {YOLOV8N_PATH}, {IVAP_TH_PPE_CORE_PATH}")

    if args.install_ppe_core:
        install_ppe_core(Path(args.install_ppe_core), models_dir, force=args.force)

    if not args.check_only:
        download_yolov8n(models_dir / YOLOV8N_FILENAME, force=args.force)

    sys.exit(print_status(models_dir))


if __name__ == "__main__":
    main()
