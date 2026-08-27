# Ops Go-Live Checklist (SaaS PPE)

**สำหรับ:** ทีม infra / ops / support — **ไม่ใช่**งานเขียนฟีเจอร์  
**คู่กับ:** [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md) · Plan Hub การ์ด `g-a*` / `g-smoke` / `g-24h`  
**อัปเดต:** ส.ค. 2569

> โค้ดเส้นทาง PPE พร้อมแล้ว — รายการด้านล่างต้องทำบน **สภาพแวดล้อมจริง** ก่อนเปิด tenant ลูกค้า

---

## A. Production deploy (P0)

| # | งาน | Owner | ผ่านเมื่อ |
|---|------|-------|-----------|
| A1 | Deploy full stack (`frontend`, `api`, `worker` GPU, `postgres`, `pgbouncer`, `redis`) | infra | healthchecks เขียว |
| A2 | เปลี่ยน secrets — `SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `GRAFANA_PASSWORD` ไม่ใช้ค่า seed | infra | ไม่มีค่า default ใน prod `.env` |
| A3 | `DEBUG=0`, `ENVIRONMENT=production` | infra | API fail-fast ผ่าน; `/docs` ปิด |
| A4 | TLS + โดเมน — HTTPS/WSS; `CORS_ORIGINS` ตรงโดเมนลูกค้า | infra | browser ไม่มี mixed content / CORS error |
| A5 | Worker ถึงกล้อง RTSP (VPN/firewall) | infra + ลูกค้า IT | ping จาก subnet worker ผ่าน |
| A6 | `alembic upgrade head` → **`045_face_embedding_ivfflat`** | infra | migration log สำเร็จ |
| A7 | Bootstrap PPE weights + `sync_platform_models` | ops | `GET /superadmin/platform-models/health` → `all_healthy` |
| A8 | Backup schedule + restore drill 1 ครั้ง | ops | log ใน runbook |

## B. Tenant + smoke (P0)

| # | งาน | ผ่านเมื่อ |
|---|------|-----------|
| B1 | สร้าง company + `company_admin` บน prod | login ไทยได้ |
| B2 | CLI: `smoke_go_live --ppe-flow` | preset + start/stop/restart ผ่าน |
| B3 | Manual G.1: Live 5 นาที + event `head` + LINE/Webhook + แก้ `stream_url` | checklist G.1 ติ๊กครบ |
| B4 | RTSP ไซต์ ≥ 3 สถานการณ์ (กลางแจ้ง/ในอาคาร/กลางคืน) | บันทึกผล false alarm |

## C. Soak + capacity (P1/P2)

| # | งาน | ผ่านเมื่อ |
|---|------|-----------|
| C1 | Pipeline running ข้ามคืน — heartbeat ปกติ | `python -m scripts.soak_pipelines --duration 86400` (ดู `docs/perf-capacity-p2.md`) |
| C2 | Chaos: heartbeat-drop / Redis restart — auto-resume | `python -m scripts.chaos_auto_resume --mode heartbeat-drop\|redis-restart` |
| C3 | ดิสก์ snapshots ไม่โตผิดปกติ (retention) | ตรวจ volume + retention policy |
| C4 | Multi-stream 4–8 cams @ target fps (A2.3) | soak `--min-pipelines 4 --min-fps 1 --duration 600` |
| C5 | k6 nightly ต่อ staging | secrets `LOAD_TEST_*` + workflow `load-nightly.yml` |

## D. เอกสารก่อนมอบลูกค้า (P0)

| เอกสาร | กรอกอะไร |
|--------|----------|
| [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) | URL prod, อีเมล/LINE support, ตาราง SLA |
| [runbook-support-SaaS-PPE.md](./runbook-support-SaaS-PPE.md) | on-call, escalation, prod compose project |
| [สัญญา-SaaS-PPE-ข้อจำกัด-AI.md](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) | ธุรกิจ + counsel sign-off |
| [docs/pdpa/](./pdpa/) | counsel review (engineering พร้อมแล้ว) |

## E. อย่าเปิดลูกค้าถ้าขาด

1. Production + secrets + TLS  
2. น้ำหนัก `yolov8n` + `ivap_th_ppe_core_v1` บน worker  
3. กล้องลูกค้าเข้าถึงได้จาก worker  
4. Live + Events + แจ้งเตือนทดสอบจริง  
5. คู่มือ/runbook ภาษาไทยที่กรอกช่องทางติดต่อแล้ว  

---

*Artifact ใน repo นี้เตรียม template ให้ครบ — การติ๊ก deploy จริงอยู่ที่ทีม ops*
