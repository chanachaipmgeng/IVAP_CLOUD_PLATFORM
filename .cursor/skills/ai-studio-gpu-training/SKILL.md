---
name: ai-studio-gpu-training
description: ทักษะแก้ปัญหา GPU training (CUDA OOM / no kernel image), การ resume จาก checkpoint และ lifecycle ของ training job ใน AI Studio
---
# AI Studio — GPU Training & Resume Skill

ใช้เมื่อ training job ล้มเหลว/ค้าง หรือต้องเทรนต่อ ภาพรวมหมวดดูที่ `.cursor/rules/ai-studio-gpu-training.mdc`

## โครงสร้างที่เกี่ยวข้อง
- API: `endpoints/ai_studio.py` — POST `/train` (create+enqueue), GET `/train`(+`/{id}`), POST `/train/{id}/cancel`, DELETE `/train/{id}` (เฉพาะ completed/failed)
- service: `ai_studio_service.py` (job lifecycle, `enqueue_training_job`)
- worker: `training_worker.py` (consume คิว, progress, เทรนจาก `DatasetVersion.storage_path`), `yolo_train_runner.py` (เทรน YOLO จริงเมื่อ `AI_CORE_TRAIN=false`), `ivap_vision/ai_core_train.py` (ส่งงานไป registry เมื่อ `AI_CORE_TRAIN=true`), `training_cuda_guard.py` (เช็ค VRAM ก่อนเริ่ม)
- dataset: ชื่อคลาสอยู่ใน `data.yaml` ของสำเนาทำงาน; สแนปช็อตอยู่ที่ `versions/v_<ts>/`; zip ที่ส่งให้ core ไม่รวมโฟลเดอร์ `versions/`
- progress: Redis `ai_vision:training_progress:{job_id}` + pub/sub log channel
- artifacts: `MODEL_ARTIFACTS_DIR/<job_id>`, YOLO run `{project}/{run_name}/weights/{best,last}.pt`

## วินิจฉัย GPU training failure
`training_cuda_guard.is_cuda_training_failure(exc)` แยกชนิด error; ใช้ `cuda_training_failure_hint()` เป็นคำแนะนำมาตรฐาน:

1. **"no kernel image" / GPU ใหม่ (RTX 50 / sm_120)** — worker image ยังไม่รองรับ → rebuild ด้วย PyTorch cu128:
   `docker compose build training-worker worker` → `docker compose up -d training-worker worker`
2. **CUDA out of memory** — GPU แชร์กับ inference worker → `docker compose stop worker` แล้ว retry; หรือลด `batch_size`/`imgsz`
3. **VRAM ต่ำตั้งแต่เริ่ม** — `prepare_cuda_for_training()` จะ raise `TrainingCudaUnavailableError` เมื่อ free < `TRAINING_CUDA_MIN_FREE_MIB` (default 2048). ปรับ env นี้ หรือหยุด inference worker
4. **ไม่มี GPU / ต้องเทรนบน CPU** — `device=cpu` หรือใช้ override:
   `docker compose -f docker-compose.yml -f docker-compose.worker-cpu.yml up -d training-worker`

> เช็ค VRAM สด: log "CUDA before training: ... free=X MiB / total=Y MiB" จาก `prepare_cuda_for_training` (เรียก `torch.cuda.empty_cache()` + `mem_get_info` ก่อนทุกครั้ง)

## Resume จาก checkpoint
- `yolo_train_runner` รองรับ `resume=True` → โหลด `{project}/{run_name}/weights/last.pt` แล้วเรียก Ultralytics `train(resume=True, device=..., exist_ok=True)` (กู้ args/epoch จาก checkpoint)
- **ต้องมี `last.pt` อยู่จริง** ไม่งั้น runner raise "Cannot resume: checkpoint missing" → ถ้าหายต้องเริ่มใหม่
- ส่ง `resume` ผ่าน task payload (`training_worker` อ่าน `task.get("resume")`); progress รายงานต่อจาก epoch ที่ทำไปแล้ว
- ผลลัพธ์: `best.pt` (fallback `last.pt`) ใต้ run directory → เข้าสู่ evaluation/promotion gate

## หลัง training
- evaluation: `evaluation_runner.py` / `model_evaluation_service.py`; ต้องผ่าน `promotion_gate` (เกณฑ์ metric) ก่อนเลื่อนเป็นโมเดลใช้งาน
- ลบ job ที่ค้าง: ต้อง cancel ก่อน (DELETE เฉพาะ completed/failed) — DELETE จะลบ `MODEL_ARTIFACTS_DIR/<job_id>` + YOLO `_train_runs/<job_id>` + Redis progress key

## หมายเหตุ build
training-worker = image เดียวกับ inference worker (`Dockerfile.worker`), torch pin `2.11.0`/torchvision `0.26.0`/torchaudio `2.11.0` — ดู `.cursor/rules/ai-worker.mdc`
