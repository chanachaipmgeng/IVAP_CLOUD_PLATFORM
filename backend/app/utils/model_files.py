"""รายการ/แสดง UI — อ้างอิงน้ำหนักบน `models/` (API mount `/app/models_store` หรือ repo ตอน dev)."""

from __future__ import annotations

import os
from pathlib import Path

# นามสกุลที่ seed + worker รองรับ
MODEL_WEIGHT_SUFFIXES: frozenset[str] = frozenset({".pt", ".pth", ".onnx", ".engine"})

# `backend/app/utils/...` →  repo root/AI_VISION
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_REPO_MODELS_DIR = _REPO_ROOT / "models"

# Docker API / worker mount
_CONTAINERS_STORE = Path("/app/models_store")


def get_models_store_dir() -> Path:
    """โฟลเดอร์จริงสำหรับเขียนไฟล์น้ำหนัก — override ด้วย ``MODELS_STORE_DIR`` ในเทส."""
    return Path(os.environ.get("MODELS_STORE_DIR", str(_CONTAINERS_STORE))).resolve()

_FACE_LIKE_TYPES = frozenset({"insightface", "face_recognition", "face"})

# น้ำหนัก YOLO / object — ต้องมีไฟล์บน disc ถึงจะโชว์
_WEIGHT_TYPES = frozenset(
    {
        "yolov8",
        "yolo",
        "yolov5",
        "yolov8_pose",
        "object_detection",
    }
)


def _basename_from_db_path(file_path: str) -> str | None:
    if not file_path or not str(file_path).strip():
        return None
    p = str(file_path).replace("\\", "/")
    for prefix in ("/app/models_store/", "models_store/"):
        if p.startswith(prefix) or f"/{prefix.rstrip('/')}/" in p:
            return Path(p).name
    if p.startswith(_CONTAINERS_STORE.as_posix()):
        return Path(p).name
    return None


def weight_file_exists_resolvable(file_path: str) -> bool:
    """True ถ้าไฟล์น้ำหนักมีบน host (repo `models/`) หรือใน container `models_store`."""
    p = (file_path or "").strip()
    if not p:
        return False
    name = _basename_from_db_path(p)
    if name and Path(name).suffix.lower() in MODEL_WEIGHT_SUFFIXES:
        c = get_models_store_dir() / name
        r = _REPO_MODELS_DIR / name
        if c.is_file() or r.is_file():
            return True
    # ทดสอบ: path ตรง ๆ (เช่น ไฟล์ชั่วคราว) หรือ path แบบ VOD
    pl = Path(p)
    if pl.suffix and pl.suffix.lower() in MODEL_WEIGHT_SUFFIXES and pl.is_file():
        return True
    return False


def is_ai_model_visible_in_ui(
    model_type: str | None,
    file_path: str | None,
) -> bool:
    """
    โมเดล face/insight แบบ `buffalo_l` ไม่วัดไฟล์ใน `models/`.
    น้ำหนัก YOLO ฯลฯ — ต้อง resolve ไฟล์ได้; อื่น ๆ ยังแสดง (backward compat).
    """
    t = (model_type or "").lower()
    if t in _FACE_LIKE_TYPES:
        return True
    if t in _WEIGHT_TYPES:
        if not (file_path or "").strip():
            return False
        if weight_file_exists_resolvable(str(file_path)):
            return True
        return False
    # ประเภท custom / ไม่รู้ — กันซ่อน: ต้องมี file_path
    fp = (file_path or "").strip()
    if not fp:
        return False
    if Path(fp).suffix.lower() in MODEL_WEIGHT_SUFFIXES and not weight_file_exists_resolvable(fp):
        return False
    return True
