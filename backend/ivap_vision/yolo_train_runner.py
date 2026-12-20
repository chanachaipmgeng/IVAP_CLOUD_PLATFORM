"""
รัน Ultralytics YOLO train แบบ synchronous (เรียกจาก asyncio.to_thread ใน training-worker).
"""

from __future__ import annotations

import csv
import logging
import os
import shutil
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


def _mlflow_enabled() -> bool:
    """Phase 4.1 — opt-in MLflow logging gated by ``MLFLOW_TRACKING_URI``."""
    return bool(os.environ.get("MLFLOW_TRACKING_URI"))


def _open_mlflow_run(run_name: str, params: dict[str, Any]):
    """Return a context manager that yields ``mlflow_run_id`` or ``None``.

    Falls back to a no-op contextmanager when MLflow isn't installed or the
    ``MLFLOW_TRACKING_URI`` env var is unset, so training keeps working in
    environments without the optional dependency.
    """
    if not _mlflow_enabled():
        from contextlib import nullcontext

        return nullcontext(None)
    try:
        import mlflow  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        logger.warning(
            "MLFLOW_TRACKING_URI set but mlflow package unavailable; skipping tracking"
        )
        from contextlib import nullcontext

        return nullcontext(None)

    experiment = os.environ.get("MLFLOW_EXPERIMENT_NAME", "ivap-training")
    try:
        mlflow.set_experiment(experiment)
        run = mlflow.start_run(run_name=run_name)
    except Exception:
        logger.exception("Failed to start MLflow run %s", run_name)
        from contextlib import nullcontext

        return nullcontext(None)

    try:
        mlflow.log_params(
            {k: v for k, v in params.items() if isinstance(v, (str, int, float, bool))}
        )
    except Exception:
        logger.exception("Failed to log MLflow params")

    class _MlflowCtx:
        def __init__(self, run_obj):
            self._run = run_obj
            self.run_id = run_obj.info.run_id if run_obj else None

        def __enter__(self):
            return self.run_id

        def __exit__(self, exc_type, exc, tb):
            try:
                mlflow.end_run()
            except Exception:
                pass

    return _MlflowCtx(run)


def collect_runtime_versions() -> dict[str, str]:
    """Phase 4.2 — capture runtime versions for reproducibility."""
    info: dict[str, str] = {}
    try:
        import torch  # type: ignore[import-not-found]

        info["torch_version"] = torch.__version__
        info["cuda_version"] = getattr(torch.version, "cuda", "") or ""
    except ModuleNotFoundError:
        pass
    try:
        import ultralytics  # type: ignore[import-not-found]

        info["ultralytics_version"] = getattr(ultralytics, "__version__", "unknown")
    except ModuleNotFoundError:
        pass
    info["git_sha"] = os.environ.get("GIT_SHA", "")
    return info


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
_FLOAT_KEYS = frozenset(
    {
        "lr0",
        "lrf",
        "dropout",
        "label_smoothing",
        "weight_decay",
        "momentum",
        "warmup_momentum",
    }
)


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
                if (
                    key in ("workers", "patience", "warmup_epochs", "save_period")
                    and v < 0
                ):
                    continue
                out[key] = v
            elif key in _FLOAT_KEYS:
                out[key] = float(raw)
            elif key in (
                "rect",
                "cos_lr",
                "close_mosaic",
                "deterministic",
                "single_cls",
                "amp",
            ):
                if isinstance(raw, bool):
                    out[key] = raw
                elif isinstance(raw, (int, float)):
                    out[key] = bool(int(raw))
                elif isinstance(raw, str) and raw.lower() in (
                    "true",
                    "false",
                    "0",
                    "1",
                ):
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
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames[:] = [d for d in dirnames if d not in ("versions", "__MACOSX")]
        if "__MACOSX" in dirpath.replace("\\", "/").split(os.sep):
            continue
        if "data.yaml" in filenames:
            return os.path.join(dirpath, "data.yaml")
    return None


def _metrics_to_jsonable(metrics_obj: Any) -> dict[str, float]:
    """Flatten Ultralytics ``results_dict`` to plain floats.

    Output is the top-level scalar metrics: ``mAP50``, ``mAP50-95``,
    ``metrics/precision(B)``, ``metrics/recall(B)``, ``fitness``, etc.
    For per-class breakdown and confusion matrix use ``extract_full_metrics``.
    """
    raw = (
        getattr(metrics_obj, "results_dict", None) if metrics_obj is not None else None
    )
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


def extract_full_metrics(metrics_obj: Any) -> dict[str, Any]:
    """Return a richer dict: ``{metrics, per_class, confusion_matrix, class_names}``.

    Phase 1.2 — call this on the result of ``model.val()`` to capture per-class
    AP / precision / recall and confusion matrix in addition to overall mAP.
    Safely returns empty fields when the metric object doesn't expose them.
    """
    out: dict[str, Any] = {
        "metrics": _metrics_to_jsonable(metrics_obj),
        "per_class": {},
        "confusion_matrix": None,
        "class_names": [],
    }
    if metrics_obj is None:
        return out

    # Class names → list[str]
    names = getattr(metrics_obj, "names", None)
    if isinstance(names, dict):
        # Ultralytics returns {0: 'person', 1: 'car', ...}
        try:
            out["class_names"] = [str(names[i]) for i in sorted(names.keys())]
        except Exception:
            out["class_names"] = [str(v) for v in names.values()]
    elif isinstance(names, (list, tuple)):
        out["class_names"] = [str(v) for v in names]

    # Per-class AP / P / R via results.box.maps (numpy array)
    box = getattr(metrics_obj, "box", None)
    if box is not None:
        try:
            maps = getattr(box, "maps", None)  # AP@0.5:0.95 per class
            ap50_per_class = getattr(box, "ap50", None)  # legacy attribute names vary
            p_per_class = getattr(box, "p", None)
            r_per_class = getattr(box, "r", None)
            class_indices = getattr(box, "ap_class_index", None)

            def _at(arr, idx):
                if arr is None:
                    return None
                try:
                    return float(arr[idx])
                except Exception:
                    return None

            for ci_local, class_idx in enumerate(
                class_indices if class_indices is not None else []
            ):
                try:
                    name = (
                        out["class_names"][int(class_idx)]
                        if class_idx < len(out["class_names"])
                        else f"class_{int(class_idx)}"
                    )
                except Exception:
                    name = f"class_{int(class_idx)}"
                out["per_class"][name] = {
                    "AP50": _at(ap50_per_class, ci_local),
                    "AP50_95": _at(maps, ci_local) if maps is not None else None,
                    "precision": _at(p_per_class, ci_local),
                    "recall": _at(r_per_class, ci_local),
                }
        except Exception:
            pass

    # Confusion matrix
    cm_obj = getattr(metrics_obj, "confusion_matrix", None)
    if cm_obj is not None:
        try:
            mat = getattr(cm_obj, "matrix", None)
            if mat is not None:
                try:
                    out["confusion_matrix"] = mat.astype(int).tolist()
                except Exception:
                    out["confusion_matrix"] = [[int(v) for v in row] for row in mat]
        except Exception:
            pass

    return out


def read_completed_epochs_from_run(models_dir: str, run_name: str) -> int:
    """Last completed epoch from Ultralytics ``results.csv`` (0 if missing)."""
    csv_path = os.path.join(models_dir, "_train_runs", run_name, "results.csv")
    if not os.path.isfile(csv_path):
        return 0
    max_ep = 0
    try:
        with open(csv_path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                raw = (row.get("epoch") or "").strip()
                if not raw:
                    continue
                try:
                    max_ep = max(max_ep, int(float(raw)))
                except ValueError:
                    continue
    except OSError:
        return 0
    return max(0, max_ep)


def _device_uses_cuda(device: str | int) -> bool:
    if isinstance(device, int) and not isinstance(device, bool):
        return device >= 0
    return str(device).strip().lower().startswith("cuda")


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
    resume: bool = False,
) -> tuple[str, dict[str, float]]:
    """
    เทรน YOLO แล้วคืน (path ของ best.pt ภายใต้ run, metrics dict).

    on_epoch(completed_epochs, total_epochs) ถูกเรียกหลังจบแต่ละ epoch (ใน thread เดียวกับ train).

    ``resume=True`` — โหลด ``{project}/{run_name}/weights/last.pt`` และเรียก Ultralytics
    ``train(resume=True)`` (ต่อ epoch / hyperparameters จาก checkpoint เดิม).
    """
    os.makedirs(yolo_cache_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    from ultralytics import YOLO

    data_yaml = os.path.abspath(data_yaml)
    if not resume and not os.path.isfile(data_yaml):
        raise FileNotFoundError(f"data.yaml not found: {data_yaml}")

    project = os.path.join(models_dir, "_train_runs")
    os.makedirs(project, exist_ok=True)

    last_weights = os.path.join(project, run_name, "weights", "last.pt")
    if resume:
        if not os.path.isfile(last_weights):
            raise FileNotFoundError(
                f"Cannot resume: checkpoint missing ({last_weights}). "
                "Train from scratch or fix MODELS_DIR volume mount."
            )
        model = YOLO(last_weights)
    else:
        model = YOLO(base_model)

    def _report_epoch_progress(trainer: Any, *, end_of_epoch: bool) -> None:
        if on_epoch is None:
            return
        idx = int(getattr(trainer, "epoch", 0))
        if end_of_epoch:
            done = min(epochs, idx + 1)
        else:
            # On resume, ``epoch`` is the next index to run (= epochs already completed).
            done = min(epochs, max(0, idx))
        on_epoch(done, epochs)

    def _on_train_epoch_end(trainer: Any) -> None:
        _report_epoch_progress(trainer, end_of_epoch=True)

    if not resume:

        def _on_train_start(trainer: Any) -> None:
            _report_epoch_progress(trainer, end_of_epoch=False)

        model.add_callback("on_train_start", _on_train_start)
    model.add_callback("on_train_epoch_end", _on_train_epoch_end)

    extras = {k: v for k, v in (train_extras or {}).items() if k in _TRAIN_EXTRA_KEYS}
    # DataLoader worker processes — Ultralytics default is 8 but Docker's
    # default /dev/shm (64MB) overflows with workers>0. The compose file
    # bumps training-worker to shm_size=4gb so we can safely default to
    # parallel loading; per-job override still possible via train_extras.
    if "workers" not in extras:
        try:
            # S108: only *sizing* the shm mount to pick DataLoader worker count;
            # nothing is created or opened under /dev/shm here.
            shm = os.statvfs("/dev/shm")  # noqa: S108
            shm_total_bytes = shm.f_blocks * shm.f_frsize
        except (OSError, AttributeError):
            shm_total_bytes = 0
        # Need ~512MB per worker for typical YOLO image batches.
        if shm_total_bytes >= 4 * 1024 * 1024 * 1024:
            extras["workers"] = 8
        elif shm_total_bytes >= 1 * 1024 * 1024 * 1024:
            extras["workers"] = 4
        elif shm_total_bytes >= 256 * 1024 * 1024:
            extras["workers"] = 2
        else:
            extras["workers"] = 0
    # Image cache: ``ram`` speeds epochs but uses host RAM; on shared-GPU hosts
    # prefer ``disk`` (env TRAINING_YOLO_CACHE) to reduce pressure during val.
    if "cache" not in extras:
        cache_default = os.environ.get("TRAINING_YOLO_CACHE", "").strip().lower()
        if cache_default in ("ram", "disk"):
            extras["cache"] = cache_default
        elif cache_default in ("0", "false", "off", "none"):
            extras["cache"] = False
        elif _device_uses_cuda(device):
            extras["cache"] = "disk"
        else:
            extras["cache"] = "ram"
    if "amp" not in extras:
        amp_env = os.environ.get("TRAINING_YOLO_AMP", "1").strip().lower()
        extras["amp"] = amp_env not in ("0", "false", "no", "off")

    mlflow_params = {
        "base_model": last_weights if resume else base_model,
        "epochs": int(epochs),
        "batch": int(batch),
        "imgsz": int(imgsz),
        "device": str(device),
        "resume": resume,
        **extras,
    }
    mlflow_ctx = _open_mlflow_run(run_name, mlflow_params)

    def _on_train_epoch_end_mlflow(trainer: Any) -> None:
        if not _mlflow_enabled():
            return
        try:
            import mlflow  # type: ignore[import-not-found]

            metrics = getattr(trainer, "metrics", None)
            if isinstance(metrics, dict):
                step = int(getattr(trainer, "epoch", -1)) + 1
                for k, v in metrics.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        mlflow.log_metric(str(k), float(v), step=step)
        except Exception:
            pass

    model.add_callback("on_train_epoch_end", _on_train_epoch_end_mlflow)

    with mlflow_ctx:
        if resume:
            # Ultralytics restores run args from checkpoint; pass device explicitly.
            model.train(resume=True, device=device, exist_ok=True)
        else:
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
                plots=True,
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
        raise RuntimeError(
            "Training finished but best.pt / last.pt not found under run directory"
        )

    # Phase 1.2: keep per-class metrics + confusion matrix in addition to scalar mAP
    metrics: dict[str, float] = {}
    full_metrics: dict[str, Any] = {
        "metrics": {},
        "per_class": {},
        "confusion_matrix": None,
        "class_names": [],
    }
    try:
        val_metrics = model.val(
            data=data_yaml,
            split="val",
            plots=True,  # Phase 1.5: keep PR / confusion matrix PNG artifacts
            verbose=False,
            device=device,
            project=project,
            name=f"{run_name}_val",
            exist_ok=True,
        )
        full_metrics = extract_full_metrics(val_metrics)
        metrics = full_metrics.get("metrics") or _metrics_to_jsonable(val_metrics)
    except Exception:
        fallback_obj = getattr(trainer, "metrics", None) if trainer else None
        try:
            full_metrics = extract_full_metrics(fallback_obj)
        except Exception:
            full_metrics = {
                "metrics": _metrics_to_jsonable(fallback_obj),
                "per_class": {},
                "confusion_matrix": None,
                "class_names": [],
            }
        metrics = full_metrics.get("metrics") or {}

    out_metrics: dict[str, Any] = dict(metrics)
    out_metrics["__per_class__"] = full_metrics.get("per_class") or {}
    cm = full_metrics.get("confusion_matrix")
    if cm is not None:
        out_metrics["__confusion_matrix__"] = cm
    if full_metrics.get("class_names"):
        out_metrics["__class_names__"] = full_metrics["class_names"]

    # Phase 4.1 — push run artifacts (results.csv, confusion_matrix.png, …) to MLflow.
    if _mlflow_enabled():
        try:
            import mlflow  # type: ignore[import-not-found]

            mlflow.log_metrics(
                {k: v for k, v in metrics.items() if isinstance(v, (int, float))}
            )
            run_dir = os.path.join(project, run_name)
            if os.path.isdir(run_dir):
                mlflow.log_artifacts(run_dir, artifact_path="ultralytics")
            mlflow.set_tag("training_run_name", run_name)
        except Exception:
            logger.exception("MLflow log_artifacts failed for %s", run_name)

    return os.path.abspath(best_src), out_metrics


def copy_weights_to_model_store(src_pt: str, dest_pt: str) -> None:
    os.makedirs(os.path.dirname(dest_pt) or ".", exist_ok=True)
    shutil.copy2(src_pt, dest_pt)


def run_yolo_sweep_sync(
    *,
    data_yaml: str,
    base_model: str,
    search_space: dict[str, Any],
    n_trials: int,
    models_dir: str,
    run_name: str,
    device: str | int,
    yolo_cache_dir: str,
) -> dict[str, Any]:
    """Phase 4.3 MVP — wrap Ultralytics ``model.tune()`` for HP search.

    ``search_space`` mirrors Ultralytics' ``space`` argument; pass an empty
    dict to use the library default. Returns a summary dict containing the
    best hyperparameters and the path to the resulting weights, if any.
    """
    os.makedirs(yolo_cache_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)
    from ultralytics import YOLO

    data_yaml = os.path.abspath(data_yaml)
    if not os.path.isfile(data_yaml):
        raise FileNotFoundError(f"data.yaml not found: {data_yaml}")
    project = os.path.join(models_dir, "_sweep_runs")
    os.makedirs(project, exist_ok=True)

    model = YOLO(base_model)
    tune_kwargs: dict[str, Any] = {
        "data": data_yaml,
        "iterations": int(n_trials),
        "device": device,
        "project": project,
        "name": run_name,
        "exist_ok": True,
        "plots": False,
        "save": True,
    }
    if search_space:
        tune_kwargs["space"] = search_space

    result = model.tune(**tune_kwargs)

    summary: dict[str, Any] = {
        "iterations": int(n_trials),
        "best_metrics": _metrics_to_jsonable(result) if result is not None else {},
    }
    best_dir = os.path.join(project, run_name)
    best_weights = os.path.join(best_dir, "weights", "best.pt")
    if os.path.isfile(best_weights):
        summary["best_weights"] = os.path.abspath(best_weights)
    csv = os.path.join(best_dir, "tune_results.csv")
    if os.path.isfile(csv):
        summary["results_csv"] = os.path.abspath(csv)
    return summary
