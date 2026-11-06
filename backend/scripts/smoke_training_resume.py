#!/usr/bin/env python3
"""
Smoke-test training **resume** against a live API + Docker ``training-worker``.

Why ``docker compose stop training-worker``?
  ``POST .../cancel`` only updates the DB; the worker process keeps training and
  will eventually mark the job **completed**. To get **failed** + ``last.pt`` on
  the shared ``models`` volume, we stop the worker mid-run, then cancel the
  stuck **running** job, restart the worker, and call ``POST .../resume``.

Prereqs:
  - Docker CLI + compose v2; repo root contains ``docker-compose.yml``.
  - Stack up: ``api``, ``redis``, ``postgres``, ``pgbouncer``, ``training-worker``.
  - ``./models`` mounted at ``/app/models_store`` on **api** and **training-worker**.

Usage::
    cd backend && python -m scripts.smoke_training_resume

Env:
  API_BASE_URL          default ``http://127.0.0.1:8000/api/v1``
  COMPOSE_PROJECT_DIR   default parent of ``backend/`` (repo root)
  SMOKE_EMAIL / SMOKE_PASSWORD   default Acme admin mockup
  SMOKE_DEVICE          default ``cuda:0`` (use ``cpu`` with CPU worker override)

Requires outbound HTTPS once (picsum.photos JPEG for the YOLO zip).
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import httpx

API_BASE = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
EMAIL = os.environ.get("SMOKE_EMAIL", "admin@acmemfg.com")
PASSWORD = os.environ.get("SMOKE_PASSWORD", "password123")
DEVICE = os.environ.get("SMOKE_DEVICE", "cuda:0")
# Repo root (``AI_VISION/``), not ``backend/``
COMPOSE_ROOT = Path(
    os.environ.get("COMPOSE_PROJECT_DIR", str(Path(__file__).resolve().parents[2]))
).resolve()


def _compose(
    args: list[str], *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    # S603/S607: operator-run smoke script; argv list (no shell) built from code
    # constants, and `docker` is resolved from PATH on purpose (host-specific).
    return subprocess.run(  # noqa: S603
        ["docker", "compose", *args],  # noqa: S607
        cwd=str(COMPOSE_ROOT),
        capture_output=True,
        text=True,
        check=check,
    )


def _checkpoint_on_api_volume(job_uuid: str, *, min_size: int = 500_000) -> bool:
    """True when ``last.pt`` exists on the **api** container (same bind mount as worker)."""
    hx = job_uuid.replace("-", "")
    code = (
        "import os,sys;"
        f"p='/app/models_store/_train_runs/{hx}/weights/last.pt';"
        "ok=os.path.isfile(p) and os.path.getsize(p)>="
        f"{min_size};"
        "sys.exit(0 if ok else 1)"
    )
    r = _compose(["exec", "-T", "api", "python", "-c", code], check=False)
    return r.returncode == 0


def _tiny_yolo_zip(client: httpx.Client) -> bytes:
    r = client.get(
        "https://picsum.photos/seed/ivap-smoke/128/128",
        follow_redirects=True,
        timeout=30.0,
    )
    r.raise_for_status()
    img_bytes = r.content

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "data.yaml",
            "train: train/images\nval: valid/images\ntest: test/images\nnc: 1\nnames: ['obj']\n",
        )
        for i in range(12):
            zf.writestr(f"train/images/{i:02d}.jpg", img_bytes)
            zf.writestr(f"train/labels/{i:02d}.txt", "0 0.5 0.5 0.9 0.9\n")
        for i in range(4):
            zf.writestr(f"valid/images/v{i}.jpg", img_bytes)
            zf.writestr(f"valid/labels/v{i}.txt", "0 0.5 0.5 0.9 0.9\n")
    return buf.getvalue()


def main() -> int:
    print(
        f"API_BASE={API_BASE} device={DEVICE} COMPOSE_ROOT={COMPOSE_ROOT}", flush=True
    )

    try:
        _compose(["version"], check=True)
    except FileNotFoundError:
        print("docker CLI not found", flush=True)
        return 1
    except subprocess.CalledProcessError as e:
        print("docker compose failed:", e.stderr or e.stdout, flush=True)
        return 1

    with httpx.Client(timeout=120.0) as client:
        r = client.post(
            f"{API_BASE}/auth/login", json={"email": EMAIL, "password": PASSWORD}
        )
        if r.status_code != 200:
            print("LOGIN FAILED", r.status_code, r.text[:500], flush=True)
            return 1
        token = r.json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        r = client.post(
            f"{API_BASE}/ai-studio/datasets",
            headers=h,
            json={"name": "smoke-resume-ds", "category": "detection"},
        )
        if r.status_code != 201:
            print("CREATE DATASET FAILED", r.status_code, r.text[:500], flush=True)
            return 1
        ds_id = r.json()["id"]
        print(f"dataset_id={ds_id}", flush=True)

        zip_bytes = _tiny_yolo_zip(client)
        r = client.post(
            f"{API_BASE}/ai-studio/datasets/{ds_id}/yolo-zip",
            headers=h,
            files={"file": ("smoke.zip", zip_bytes, "application/zip")},
        )
        if r.status_code != 201:
            print("YOLO ZIP FAILED", r.status_code, r.text[:500], flush=True)
            return 1
        print("yolo-zip ok", r.json(), flush=True)

        body = {
            "dataset_id": ds_id,
            "base_model": "yolov8n.pt",
            "config": {
                "epochs": 30,
                "batch_size": 2,
                "imgsz": 320,
                "workers": 0,
                "device": DEVICE,
            },
        }
        r = client.post(f"{API_BASE}/ai-studio/train", headers=h, json=body)
        if r.status_code != 201:
            print("CREATE TRAIN FAILED", r.status_code, r.text[:800], flush=True)
            return 1
        job = r.json()
        job_id: str = job["id"]
        print(f"job_id={job_id} status={job['status']}", flush=True)

        # Wait until training is running, a real ``last.pt`` exists (Ultralytics ~MB+), then interrupt.
        deadline = time.monotonic() + 900.0
        last_prog = -1
        while time.monotonic() < deadline:
            r = client.get(f"{API_BASE}/ai-studio/train/{job_id}", headers=h)
            r.raise_for_status()
            j = r.json()
            st = j["status"]
            prog = int(j.get("progress") or 0)
            if prog != last_prog:
                print(f"  poll status={st} progress={prog}", flush=True)
                last_prog = prog
            if st == "failed":
                print(
                    "JOB FAILED BEFORE STOP",
                    j.get("error_message", "")[:800],
                    flush=True,
                )
                return 1
            if st == "completed":
                print("JOB COMPLETED BEFORE STOP (increase epochs?)", flush=True)
                return 1
            if st == "running" and prog >= 5 and _checkpoint_on_api_volume(job_id):
                print(
                    "  running + progress + last.pt OK — ready to interrupt worker",
                    flush=True,
                )
                break
            time.sleep(3.0)
        else:
            print("TIMEOUT waiting for running + checkpoint", flush=True)
            return 1

        print("Stopping training-worker (simulates crash / interrupt)...", flush=True)
        st = _compose(["stop", "-t", "0", "training-worker"], check=False)
        if st.returncode != 0:
            print("docker compose stop failed:", st.stderr or st.stdout, flush=True)
            return 1
        time.sleep(2.0)

        r = client.get(f"{API_BASE}/ai-studio/train/{job_id}", headers=h)
        r.raise_for_status()
        j = r.json()
        print(f"after worker stop: status={j['status']}", flush=True)

        r = client.post(f"{API_BASE}/ai-studio/train/{job_id}/cancel", headers=h)
        if r.status_code != 200:
            print("CANCEL FAILED", r.status_code, r.text[:500], flush=True)
            _compose(["start", "training-worker"], check=False)
            return 1
        print("cancelled:", r.json().get("status"), flush=True)

        if not _checkpoint_on_api_volume(job_id):
            print("last.pt missing after worker stop — cannot resume", flush=True)
            _compose(["start", "training-worker"], check=False)
            return 1

        r = client.get(f"{API_BASE}/ai-studio/train/{job_id}", headers=h)
        r.raise_for_status()
        j = r.json()
        if not j.get("resume_available"):
            print(
                "WARN: resume_available is False in API response but last.pt exists "
                "(rebuild api image / check ``TrainingJobResponse``). Continuing resume POST.",
                flush=True,
            )

        print("Starting training-worker...", flush=True)
        st = _compose(["start", "training-worker"], check=False)
        if st.returncode != 0:
            print("docker compose start failed:", st.stderr or st.stdout, flush=True)
            return 1
        time.sleep(8.0)

        r = client.post(f"{API_BASE}/ai-studio/train/{job_id}/resume", headers=h)
        if r.status_code != 200:
            print("RESUME FAILED", r.status_code, r.text[:800], flush=True)
            if r.status_code == 404:
                print(
                    "Hint: if OpenAPI has no `/api/v1/ai-studio/train/{job_id}/resume`, "
                    "restart the api container so it loads the mounted app code.",
                    flush=True,
                )
            return 1
        print("resume accepted", r.json().get("status"), flush=True)

        deadline = time.monotonic() + 1800.0
        while time.monotonic() < deadline:
            r = client.get(f"{API_BASE}/ai-studio/train/{job_id}", headers=h)
            r.raise_for_status()
            j = r.json()
            st = j["status"]
            prog = int(j.get("progress") or 0)
            print(f"  resume poll status={st} progress={prog}", flush=True)
            if st == "completed":
                print("SMOKE OK: job completed after resume.", flush=True)
                return 0
            if st == "failed":
                print(
                    "FAILED AFTER RESUME", j.get("error_message", "")[:1200], flush=True
                )
                return 1
            time.sleep(6.0)

        print("TIMEOUT waiting for completion after resume", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
