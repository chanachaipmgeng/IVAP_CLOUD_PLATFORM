"""Hand IVAP YOLO training jobs to ai-core registry train + dataset stage."""

from __future__ import annotations

import logging
import os
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class CoreTrainError(RuntimeError):
    """Core train could not produce usable YOLO weights."""


def ai_core_registry_enabled() -> bool:
    from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

    return bool(resolve_ai_core_process_url("registry") and ai_core_api_key())


def ai_core_train_enabled() -> bool:
    from ivap_vision.ai_core_cutover import ai_core_train_requested

    return ai_core_registry_enabled() and ai_core_train_requested()


def _timeout() -> float:
    raw = os.environ.get("AI_CORE_TRAIN_TIMEOUT_SECONDS") or ""
    try:
        from worker.config import get_worker_settings

        raw = str(
            getattr(get_worker_settings(), "AI_CORE_TRAIN_TIMEOUT_SECONDS", "") or raw
        )
    except Exception:
        pass
    try:
        return float(raw or 7200.0)
    except ValueError:
        return 7200.0


def _client() -> httpx.Client:
    from ivap_vision.ai_core_urls import ai_core_api_key, resolve_ai_core_process_url

    url = resolve_ai_core_process_url("registry")
    key = ai_core_api_key()
    if not url or not key:
        raise CoreTrainError("AI_CORE_REGISTRY_URL / AI_CORE_API_KEY not configured")
    return httpx.Client(
        base_url=url,
        timeout=httpx.Timeout(120.0, connect=10.0),
        headers={"X-API-Key": key},
    )


def _zip_dataset(storage: str) -> Path:
    root = Path(storage).resolve()
    if not root.is_dir():
        raise CoreTrainError(f"dataset storage is not a directory: {storage}")
    fd, zip_name = tempfile.mkstemp(prefix="ivap-ds-", suffix=".zip")
    os.close(fd)
    zip_path = Path(zip_name)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if "versions" in rel.parts or "__MACOSX" in rel.parts:
                continue
            zf.write(path, rel.as_posix())
    return zip_path


def run_core_training_sync(
    *,
    storage: str,
    model_key: str,
    epochs: int,
    imgsz: int,
    dest_weights: str,
) -> tuple[str, dict[str, Any]]:
    """Stage dataset, submit train job, poll, download artifact.

    Raises CoreTrainError when the registry stays on TRAIN_BACKEND=stub or
    completes without a downloadable weight artifact.
    """
    zip_path = _zip_dataset(storage)
    deadline = time.time() + _timeout()
    try:
        with _client() as client:
            with zip_path.open("rb") as fh:
                staged = client.post(
                    "/v1/datasets/stage",
                    files={"file": ("dataset.zip", fh, "application/zip")},
                )
            if staged.status_code >= 400:
                raise CoreTrainError(
                    f"dataset stage failed: {staged.status_code} {staged.text[:300]}"
                )
            dataset_uri = str((staged.json() or {}).get("datasetUri") or "").strip()
            if not dataset_uri:
                raise CoreTrainError("dataset stage returned no datasetUri")

            created = client.post(
                "/v1/train/jobs",
                json={
                    "modelKey": model_key,
                    "datasetUri": dataset_uri,
                    "epochs": int(epochs),
                    "imgsz": int(imgsz),
                },
            )
            if created.status_code >= 400:
                raise CoreTrainError(
                    f"train job create failed: {created.status_code} {created.text[:300]}"
                )
            job = created.json() or {}
            job_id = str(job.get("jobId") or "").strip()
            if not job_id:
                raise CoreTrainError("train job create returned no jobId")

            while True:
                polled = client.get(f"/v1/train/jobs/{job_id}")
                if polled.status_code >= 400:
                    raise CoreTrainError(
                        f"train job poll failed: {polled.status_code} {polled.text[:300]}"
                    )
                job = polled.json() or {}
                status = str(job.get("status") or "")
                if status in {"completed", "failed", "cancelled"}:
                    break
                if time.time() > deadline:
                    raise CoreTrainError(
                        f"train job {job_id} timed out in status={status}"
                    )
                time.sleep(2.0)

            if status != "completed":
                raise CoreTrainError(
                    f"core train job {job_id} ended status={status}: {job.get('error')}"
                )

            metrics = job.get("metrics") if isinstance(job.get("metrics"), dict) else {}
            version = f"train-{job_id[:8]}"
            artifact = client.get(f"/v1/models/{model_key}/versions/{version}/artifact")
            if artifact.status_code == 404 or not artifact.content:
                raise CoreTrainError(
                    "core train completed without a weight artifact. "
                    "Default registry TRAIN_BACKEND=stub does not produce YOLO weights; "
                    "set TRAIN_BACKEND=ultralytics (docker-compose.registry.gpu.yml) "
                    "or AI_CORE_TRAIN=false for local-dev Ultralytics."
                )
            if artifact.status_code >= 400:
                raise CoreTrainError(
                    f"artifact download failed: {artifact.status_code} {artifact.text[:300]}"
                )
            dest = Path(dest_weights)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(artifact.content)
            out_metrics = dict(metrics)
            out_metrics["ai_core_job_id"] = job_id
            out_metrics["ai_core_version"] = version
            out_metrics["datasetUri"] = dataset_uri
            return str(dest), out_metrics
    finally:
        try:
            zip_path.unlink(missing_ok=True)
        except OSError:
            pass
