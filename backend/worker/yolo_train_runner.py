"""
รัน Ultralytics YOLO train แบบ synchronous (เรียกจาก asyncio.to_thread ใน training-worker).
"""
from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from typing import Any

# พารามิเตอร์ที่ส่งต่อไปยัง ultralytics YOLO.train() — whitelist เท่านั้น (กันส่งคีย์แปลกจาก API)
_TRAIN_EXTRA_KEYS: frozenset[str] = frozenset(
    {
        "workers",
        "patience",
        "warmup_epochs",
        "lr0",
        "lrf",
        "optimizer",
        "cache",
        "rect",
        "cos_lr",
        "close_mosaic",
        "amp",
        "seed",
        "deterministic",
        "single_cls",
        "dropout",
        "label_smoothing",
        "weight_decay",
        "momentum",
        "warmup_momentum",
        "save_period",
    }
)


_INT_KEYS = frozenset({"workers", "patience", "warmup_epochs", "seed", "save_period"})
_FLOAT_KEYS = frozenset({"lr0", "lrf", "dropout", "label_smoothing", "weight_decay", "momentum", "warmup_momentum"})


def sanitize_train_extras(config: dict[str, Any] | None) -> dict[str, Any]:
    """ดึงคีย์ที่อนุญาตจาก config ของงานเทรน → dict สำหรับ model.train(**)."""
    if not config:
        return {}
    out: dict[str, Any] = {}
    for key in _TRAIN_EXTRA_KEYS:
        if key not in config:
            continue
        raw = config[key]
        if raw is None or raw == "":
            continue
        try:
            if key in _INT_KEYS:
                v = int(raw)
                if key in ("workers", "patience", "warmup_epochs", "save_period") and v < 0:
                    continue
                out[key] = v
            elif key in _FLOAT_KEYS:
                out[key] = float(raw)
            elif key in ("rect", "cos_lr", "close_mosaic", "deterministic", "single_cls", "amp"):
                if isinstance(raw, bool):
                    out[key] = raw
                elif isinstance(raw, (int, float)):
                    out[key] = bool(int(raw))
                elif isinstance(raw, str) and raw.lower() in ("true", "false", "0", "1"):
                    out[key] = raw.lower() in ("true", "1")
                else:
                    continue
            elif key == "cache":
                if isinstance(raw, (bool, str)):
                    out[key] = raw
                else:
                    continue
            elif key == "optimizer":
                if isinstance(raw, str) and raw.strip():
                    out[key] = raw.strip()
        except (TypeError, ValueError):
            continue
    return out


def find_data_yaml(storage_root: str) -> str | None:
    """ค้นหาไฟล์ data.yaml แรกใต้ storage (เดียวกับแนวทางใน dataset_service)."""
    root_abs = os.path.abspath(storage_root)
    if not os.path.isdir(root_abs):
        return None
    for dirpath, _, filenames in os.walk(root_abs):
        if "__MACOSX" in dirpath.replace("\\", "/"):
            continue
        if "data.yaml" in filenames:
            return os.path.join(dirpath, "data.yaml")
    return None


def _metrics_to_jsonable(metrics_obj: Any) -> dict[str, float]:
    raw = getattr(metrics_obj, "results_dict", None) if metrics_obj is not None else None
    if not isinstance(raw, dict):
        return {}
    out: dict[str, float] = {}
    for k, v in raw.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[str(k)] = float(v)
        elif hasattr(v, "item"):
            try:
                out[str(k)] = float(v.item())
            except Exception:
                continue
    return out


def run_yolo_training_sync(
    *,
    data_yaml: str,
    base_model: str,
    epochs: int,
    batch: int,
    imgsz: int,
    models_dir: str,
    run_name: str,
    device: str | int,
    yolo_cache_dir: str,
    on_epoch: Callable[[int, int], None] | None = None,
    train_extras: dict[str, Any] | None = None,
) -> tuple[str, dict[str, float]]:
    """
    เทรน YOLO แล้วคืน (path ของ best.pt ภายใต้ run, metrics dict).

    on_epoch(completed_epochs, total_epochs) ถูกเรียกหลังจบแต่ละ epoch (ใน thread เดียวกับ train).
    """
    os.makedirs(yolo_cache_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    from ultralytics import YOLO

    data_yaml = os.path.abspath(data_yaml)
    if not os.path.isfile(data_yaml):
        raise FileNotFoundError(f"data.yaml not found: {data_yaml}")

    project = os.path.join(models_dir, "_train_runs")
    os.makedirs(project, exist_ok=True)

    model = YOLO(base_model)

    def _on_train_epoch_end(trainer: Any) -> None:
        if on_epoch is None:
            return
        # epoch ที่เพิ่งจบ = index 0-based + 1
        done = min(epochs, int(getattr(trainer, "epoch", -1)) + 1)
        on_epoch(done, epochs)

    model.add_callback("on_train_epoch_end", _on_train_epoch_end)

    extras = {k: v for k, v in (train_extras or {}).items() if k in _TRAIN_EXTRA_KEYS}
    # Docker /dev/shm มัก ~64MB — workers>0 + multiprocessing ใช้ shared memory มาก → Errno 28
    if "workers" not in extras:
        extras["workers"] = 0

    model.train(
        data=data_yaml,
        epochs=int(epochs),
        batch=int(batch),
        imgsz=int(imgsz),
        device=device,
        project=project,
        name=run_name,
        exist_ok=True,
        verbose=True,
        plots=False,
        **extras,
    )

    trainer = getattr(model, "trainer", None)
    best_src: str | None = None
    if trainer is not None:
        best_src = getattr(trainer, "best", None)
    if not best_src or not os.path.isfile(best_src):
        fallback = os.path.join(project, run_name, "weights", "best.pt")
        if os.path.isfile(fallback):
            best_src = fallback
    if not best_src or not os.path.isfile(best_src):
        last = os.path.join(project, run_name, "weights", "last.pt")
        if os.path.isfile(last):
            best_src = last
    if not best_src or not os.path.isfile(best_src):
        raise RuntimeError("Training finished but best.pt / last.pt not found under run directory")

    metrics: dict[str, float] = {}
    try:
        val_metrics = model.val(
            data=data_yaml,
            split="val",
            plots=False,
            verbose=False,
            device=device,
        )
        metrics = _metrics_to_jsonable(val_metrics)
    except Exception:
        metrics = _metrics_to_jsonable(getattr(trainer, "metrics", None) if trainer else None)

    return os.path.abspath(best_src), metrics


def copy_weights_to_model_store(src_pt: str, dest_pt: str) -> None:
    os.makedirs(os.path.dirname(dest_pt) or ".", exist_ok=True)
    shutil.copy2(src_pt, dest_pt)
