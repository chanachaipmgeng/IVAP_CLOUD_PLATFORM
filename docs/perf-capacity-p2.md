# Perf capacity P2 — soak, load, chaos, ANN index, pipeline uptime SLO

> แผน P2 จาก remaining-perf gaps: **พิสูจน์ความจุ / ความทนทาน** ไม่ใช่ฟีเจอร์ผลิตภัณฑ์
> คู่กับ: [ops-go-live-checklist.md](./ops-go-live-checklist.md) · [slo.md](./slo.md) ·
> [scripts/load/README.md](../scripts/load/README.md)

## 1. Multi-stream soak (A2.3) + 24h (g-24h)

เตรียม: start pipelines 4–8 สาย (preset `th_ppe_core` หรือ RTSP จริง) ให้สถานะ `running`

```bash
# ความจุสั้น ๆ (10 นาที) — ต้องมี ≥4 pipeline running, fps ≥ 1
cd backend
python -m scripts.soak_pipelines --url http://localhost:8000 \
  --email admin@acmemfg.com --password '…' \
  --min-pipelines 4 --min-fps 1 --duration 600 --report /tmp/soak-10m.json

# Overnight (g-24h)
python -m scripts.soak_pipelines --url https://staging.example.com \
  --email … --password … --duration 86400 --interval 60 \
  --report /tmp/soak-24h.json
```

เกณฑ์ผ่าน: ไม่มี fail streak ≥3 รอบติด (heartbeat หาย / fps ต่ำ / status ไม่ใช่ running)

## 2. k6 nightly (staging)

Workflow: `.github/workflows/load-nightly.yml` (cron 02:15 UTC + `workflow_dispatch`)

ตั้ง repo secrets:

| Secret | ใช้ทำอะไร |
|--------|-----------|
| `LOAD_TEST_BASE_URL` | เช่น `https://staging.example.com` |
| `LOAD_TEST_EMAIL` / `LOAD_TEST_PASSWORD` | tenant user บน staging |
| `LOAD_TEST_PIPELINE_ID` | (optional) สำหรับ `ws-soak.js` |

ถ้า secrets ว่าง job จะ skip แบบเขียว (ไม่ทำให้ Actions แดง)

รันมือ:
```bash
k6 run -e BASE_URL=… -e TOKEN=… scripts/load/api-read.js
```

## 3. Chaos — auto-resume

โค้ด auto-resume อยู่ใน `app/services/pipeline_health_service.py` (unit:
`tests/test_pipeline_auto_resume.py`). สคริปต์ ops:

```bash
# ตรวจเป้าหมาย
REDIS_URL=redis://localhost:6379/0 python -m scripts.chaos_auto_resume \
  --url http://localhost:8000 --email … --password … --mode dry-run

# ลบ heartbeat ใน Redis → รอ worker/API ฟื้น (grace default 120s)
REDIS_URL=redis://localhost:6379/0 python -m scripts.chaos_auto_resume \
  --mode heartbeat-drop --timeout 180 --url … --email … --password …

# restart Redis container แล้วรอ heartbeat กลับ
python -m scripts.chaos_auto_resume --mode redis-restart --timeout 180 \
  --url … --email … --password …
```

**RTSP drop (มือ):** ตัดสายกล้อง / stop MediaMTX ชั่วคราว → ดู
`PipelineReconnectStorm` + FPS กลับหลังต่อใหม่; auto-resume ทำงานเมื่อ worker
ตาย/หาย heartbeat ไม่ใช่แค่ RTSP flaky (reconnect ใน runner)

## 4. Face embedding ivfflat

Migration **`045_face_embedding_ivfflat`** สร้าง
`ix_users_face_embedding_ivfflat` (`vector_cosine_ops`, `lists=100`) ให้ตรง ADR-0003
และ query `face_embedding <=> …` ใน worker.

```bash
cd backend && alembic upgrade head
```

เมื่อ enrollments ≫ 100k ให้ rebuild ด้วย `lists` สูงขึ้น (นอก transaction /
`CREATE INDEX CONCURRENTLY`) — ดู pgvector docs

## 5. Pipeline uptime SLO

เลิก best-effort อย่างเดียว → เป้า **99.5%** (budget 0.5%) ใน `docs/slo.md`

- Recording: `slo:pipeline_unavailable:ratio{5m,1h,6h,3d}`
- Alerts: `PipelineUptimeFastBurn` / `SlowBurn` / `BudgetBurn3d`
- Unavailable = worker `up{job="inference-worker"}` ลง **หรือ** มี
  `ai_vision_pipelines_active > 0` แต่ไม่มี pipeline อ่านเฟรม (`read_fps > 0.1`)

Validate: `promtool check rules prometheus/alert.rules.yml` (CI helm job)
