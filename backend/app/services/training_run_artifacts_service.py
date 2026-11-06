"""Training run artifacts (``results.csv``, PR/confusion PNGs) under ``MODEL_ARTIFACTS_DIR``."""

from __future__ import annotations

import csv
import math
import os
from typing import Any
from uuid import UUID

from app.utils.runtime_paths import media_directories

# Mirrors ``training_worker`` copy list + common Ultralytics outputs.
TRAINING_ARTIFACT_FILENAMES: tuple[str, ...] = (
    "results.csv",
    "results.png",
    "args.yaml",
    "PR_curve.png",
    "P_curve.png",
    "R_curve.png",
    "F1_curve.png",
    "confusion_matrix.png",
    "confusion_matrix_normalized.png",
    "labels.jpg",
    "train_batch0.jpg",
    "val_batch0_pred.jpg",
)

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# Preferred loss / metric columns for the training curve chart (in order).
_CURVE_COLUMN_CANDIDATES: tuple[tuple[str, str], ...] = (
    ("train/box_loss", "Train box loss"),
    ("train/cls_loss", "Train cls loss"),
    ("train/dfl_loss", "Train dfl loss"),
    ("val/box_loss", "Val box loss"),
    ("val/cls_loss", "Val cls loss"),
    ("val/dfl_loss", "Val dfl loss"),
    ("metrics/mAP50(B)", "mAP@0.5"),
    ("metrics/mAP50-95(B)", "mAP@0.5:0.95"),
    ("metrics/precision(B)", "Precision"),
    ("metrics/recall(B)", "Recall"),
)


def _artifacts_root() -> str:
    return media_directories()["model_artifacts"]


def training_job_artifact_dir(job_id: UUID) -> str:
    return os.path.join(_artifacts_root(), str(job_id))


def _safe_artifact_name(filename: str) -> str | None:
    base = os.path.basename(filename.strip())
    if not base or base != filename.strip():
        return None
    if base not in TRAINING_ARTIFACT_FILENAMES:
        return None
    return base


def artifact_kind(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    if ext in _IMAGE_SUFFIXES:
        return "image"
    if ext in {".csv", ".yaml", ".yml"}:
        return "data"
    return "other"


def resolve_training_artifact_path(job_id: UUID, filename: str) -> str | None:
    """Return absolute path when the artifact exists and ``filename`` is allowlisted."""
    safe = _safe_artifact_name(filename)
    if not safe:
        return None
    path = os.path.join(training_job_artifact_dir(job_id), safe)
    return path if os.path.isfile(path) else None


def list_training_artifacts(job_id: UUID) -> list[dict[str, str]]:
    """List available artifact files for a completed training job."""
    root = training_job_artifact_dir(job_id)
    if not os.path.isdir(root):
        return []
    out: list[dict[str, str]] = []
    for name in TRAINING_ARTIFACT_FILENAMES:
        if os.path.isfile(os.path.join(root, name)):
            out.append(
                {
                    "name": name,
                    "kind": artifact_kind(name),
                }
            )
    return out


def _parse_float(cell: str | None) -> float | None:
    if cell is None:
        return None
    s = str(cell).strip()
    if not s or s.lower() in {
        "nan",
        "none",
        "",
        "inf",
        "-inf",
        "infinity",
        "-infinity",
    }:
        return None
    try:
        value = float(s)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def parse_results_csv(path: str) -> dict[str, Any] | None:
    """Parse Ultralytics ``results.csv`` into epochs + series for charts."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                return None
            # Normalise header keys (strip whitespace).
            rows: list[dict[str, str]] = []
            for raw in reader:
                rows.append({(k or "").strip(): (v or "") for k, v in raw.items()})

        if not rows:
            return None

        epoch_key = "epoch"
        epochs: list[int] = []
        for i, row in enumerate(rows):
            ep = _parse_float(row.get(epoch_key))
            epochs.append(int(ep) if ep is not None else i + 1)

        series: list[dict[str, Any]] = []
        sample = rows[0]
        for col_key, label in _CURVE_COLUMN_CANDIDATES:
            if col_key not in sample:
                continue
            values: list[float | None] = [
                _parse_float(row.get(col_key)) for row in rows
            ]
            if not any(v is not None for v in values):
                continue
            series.append({"name": label, "key": col_key, "values": values})

        if not series:
            return None
        return {"epochs": epochs, "series": series}
    except OSError:
        return None


def build_results_curve(job_id: UUID) -> dict[str, Any] | None:
    csv_path = os.path.join(training_job_artifact_dir(job_id), "results.csv")
    return parse_results_csv(csv_path)
