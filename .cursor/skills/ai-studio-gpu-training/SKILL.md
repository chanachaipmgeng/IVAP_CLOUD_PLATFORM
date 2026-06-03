---
name: ai-studio-gpu-training
description: Diagnoses and fixes IVAP AI Studio YOLO training failures (CUDA OOM, shared GPU with inference worker, resume from last.pt). Use when training jobs fail with AcceleratorError or cudaErrorUnknown, when debugging training-worker, resume/cancel flows, YOLO metrics, training queue, SaaS PPE model training (TH PPE Core promote), or running Docker smoke tests for training on this repo (IVAP, AI_VISION).
disable-model-invocation: false
---

# AI Studio GPU Training

## Symptom → likely cause

| Symptom | Likely cause |
|---------|----------------|
| `AcceleratorError: CUDA error: unknown error` during **validate** | GPU nearly full; inference `worker` + `training-worker` on same `cuda:0` |
| `resume_available` false but `last.pt` exists on disk | API container not restarted after code deploy, or job not `failed` |
| `POST .../resume` → 404 | API process missing route — `docker compose restart api` |
| Cancel then job becomes `completed` | Cancel is DB-only; worker kept training |

Confirm with:

```bash
docker compose exec -T training-worker nvidia-smi
docker compose ps worker training-worker
```

On ~8 GB cards, expect **>6 GB used** while `worker` is up.

## Immediate fix (single GPU)

```bash
docker compose stop worker
docker compose restart training-worker
# Retry train or POST /api/v1/ai-studio/train/{job_id}/resume
docker compose start worker   # after training finishes
```

Job config on tight VRAM: `batch_size` 1–2, `imgsz` 320–416, optional `"workers": 0`, `"device": "cpu"` (slow).

## Resume architecture (do not reimplement)

- Checkpoint: `MODELS_DIR/_train_runs/{job_id.hex}/weights/last.pt` (compose: `./models:/app/models_store` on **api** + **training-worker**).
- API: `POST /api/v1/ai-studio/train/{job_id}/resume` → `resume_training_job()` + `enqueue_training_job(..., resume=True)`.
- Worker: `training_worker.py` reads `task["resume"]`; `yolo_train_runner.run_yolo_training_sync(..., resume=True)` loads `last.pt` and calls `model.train(resume=True, device=...)`.
- UI: `resume_available` when `last.pt` exists and status is `failed`, `cancelled`, or stuck `running`.
- On resume, worker seeds progress from `results.csv` (no reset to 0%); **`yolo_train_runner`** ข้าม `on_train_start` เมื่อ `resume=True`; poll/`_on_epoch` ใช้ `max()` + epoch floor กัน progress ย้อน

## Code touchpoints

| File | Role |
|------|------|
| `worker/training_cuda_guard.py` | `prepare_cuda_for_training`, hints on CUDA failures |
| `worker/yolo_train_runner.py` | Train/resume; CUDA default `cache=disk` |
| `worker/training_worker.py` | Queue consumer, progress, fail messages |
| `app/services/ai_studio_service.py` | `resume_training_job`, `build_training_job_response` |

Before new training on CUDA, call `prepare_cuda_for_training(device)` (respects `TRAINING_CUDA_MIN_FREE_MIB`, default 2048).

## Env (training-worker in compose)

| Variable | Default | Notes |
|----------|---------|-------|
| `TRAINING_CUDA_MIN_FREE_MIB` | `2048` | Fail fast if free VRAM lower |
| `TRAINING_YOLO_CACHE` | `disk` | Avoid `ram` default on CUDA |
| `TRAINING_YOLO_AMP` | `1` | Set `0` if AMP unstable |

CPU override: `docker compose -f docker-compose.yml -f docker-compose.worker-cpu.yml up -d training-worker`.

## Smoke test (Docker stack up)

```bash
cd backend
python -m scripts.smoke_training_resume
```

Script stops `training-worker` mid-run (simulated crash), cancels job, restarts worker, calls resume. Needs HTTPS once (picsum JPEG). See [reference.md](reference.md).

## Related project docs

- Rule: `.cursor/rules/ai-studio-gpu-training.mdc`
- Worker overview: `.cursor/rules/ai-worker.mdc` (Training Worker section)
- **SaaS PPE training roadmap (TH market, promote, pipeline template):** `docs/แนวทางเทรนโมเดล-SaaS-PPE.md`
- **Go-live code plan (provision, presets — not training OOM):** `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md` + `.cursor/rules/saas-ppe-go-live.mdc`
