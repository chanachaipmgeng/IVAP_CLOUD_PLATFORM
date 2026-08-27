# Ops Go-Live Checklist (SaaS PPE)

**สำหรับ:** ทีม infra / ops / support — **ไม่ใช่**งานเขียนฟีเจอร์  
**คู่กับ:** [สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md) · Plan Hub การ์ด `g-a*` / `g-smoke` / `g-24h`  
**อัปเดต:** ส.ค. 2569

> โค้ดเส้นทาง PPE พร้อมแล้ว — ติ๊กรายการด้านล่างบน **สภาพแวดล้อมจริง (prod)**  
> Prep บน **dev compose** (ส.ค. 2569): `smoke_go_live --ppe-flow` = PASS · weights `yolov8n` + `ivap_th_ppe_core_v1` มีใน `./models/`

---

## W1 — Production foundation (P0)

| # | ID | งาน | Owner | ผ่านเมื่อ | Prod |
|---|-----|------|-------|-----------|------|
| A1 | `g-a1` | Deploy full stack (`frontend`, `api`, `worker` GPU, `postgres`, `pgbouncer`, `redis`) | infra | healthchecks เขียว | ☐ |
| A2 | `g-a2` | Secrets — `SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `GRAFANA_PASSWORD` ไม่ใช้ค่า seed | infra | ไม่มี default ใน prod `.env` | ☐ |
| A3 | `g-a2` | `DEBUG=0`, `ENVIRONMENT=production` | infra | fail-fast ผ่าน; `/docs` ปิด | ☐ |
| A4 | `g-a3` | TLS + โดเมน — HTTPS/WSS; `CORS_ORIGINS` ตรงโดเมน | infra | ไม่มี mixed content / CORS error | ☐ |
| A5 | `g-a4` | Worker ถึงกล้อง RTSP (VPN/firewall) | infra + ลูกค้า IT | ping จาก subnet worker ผ่าน | ☐ |
| A6 | — | `alembic upgrade head` → **`044_geo_coordinates`** | infra | migration สำเร็จ | ☐ |
| A7 | — | Bootstrap PPE weights + `sync_platform_models` | ops | `GET /superadmin/platform-models/health` → `all_healthy` | ☐ |

คำสั่งอ้างอิง (ปรับ URL/โปรเจ็กต์ให้ตรง prod):

```powershell
# หลัง deploy
docker compose exec api alembic upgrade head
.\scripts\bootstrap-ppe-models.ps1 -CheckOnly
docker compose exec api python -m scripts.sync_platform_models
docker compose exec api python -m scripts.smoke_go_live --url https://API_HOST --ppe-flow
```

---

## W2 — Tenant + smoke (P0)

| # | ID | งาน | ผ่านเมื่อ | Prod |
|---|-----|------|----------|------|
| B1 | `g-c1` | สร้าง company + `company_admin` บน prod | login ไทยได้ | ☐ |
| B2 | — | CLI: `smoke_go_live --ppe-flow` บน prod | preset + start/stop/restart | ☐ |
| B3 | `g-smoke` | Manual: Live 5 นาที + event `head` + LINE/Webhook + แก้ `stream_url` | ติ๊กครบ | ☐ |
| B4 | `m-1-site` | RTSP ≥ 3 สถานการณ์ (กลางแจ้ง/ในอาคาร/กลางคืน) | บันทึก false alarm / ROI | ☐ |

**Manual G.1 checklist**

1. ☐ Login `company_admin` → location → กล้อง → ping  
2. ☐ Pipeline จาก preset **TH PPE Core** → ROI (optional)  
3. ☐ Start → เปิด `/app/live/:id` ภาพต่อเนื่อง 5 นาที  
4. ☐ Event label **`head`** ใน `/app/events`  
5. ☐ LINE/Webhook มาถึงจริง  
6. ☐ Stop → `stopped` · แก้ `stream_url` → toast pipelines stopped → start ใหม่  

**บันทึกทดไซต์ `m-1-site` (อย่างน้อย 3 แถว)**

| วันที่ | สถานการณ์ | กล้อง/มุม | False alarm / ชม. | ROI ที่ใช้ | ผล |
|--------|-----------|-----------|-------------------|------------|-----|
| | กลางแจ้ง | | | | ☐ |
| | ในอาคาร | | | | ☐ |
| | กลางคืน | | | | ☐ |

---

## W3 — เอกสารมอบลูกค้า (P0)

| ID | เอกสาร | กรอกอะไร | สถานะ |
|----|--------|----------|--------|
| `doc-1` | [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) | URL prod, อีเมล/LINE support (SLA แนะนำตั้งในเทมเพลตแล้ว) | ☐ contacts |
| `doc-2` | [runbook-support-SaaS-PPE.md](./runbook-support-SaaS-PPE.md) | on-call, escalation, compose project, Grafana URL | ☐ contacts |
| `doc-3` | [สัญญา-SaaS-PPE-ข้อจำกัด-AI.md](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) | counsel + liability + ยืนยัน SLA | ☐ counsel |
| `pdpa` | [docs/pdpa/](./pdpa/) + [legal-review-prep.md](./pdpa/legal-review-prep.md) | counsel sign-off | ☐ |

---

## W4 — Soak + durability (P1)

| # | ID | งาน | Prod |
|---|-----|------|------|
| C1 | `g-24h` | Pipeline running ข้ามคืน — heartbeat ปกติ | ☐ |
| C2 | `g-24h` | Restart Redis หรือ API 1 ครั้ง — reconnect | ☐ |
| C3 | `g-24h` | ดิสก์ snapshots ไม่โตผิดปกติ (retention) | ☐ |
| C4 | `g-a6` | Backup cron รายวัน + `scripts/backup-restore-drill.sh` กับข้อมูลจริง/ staging clone | ☐ |
| C5 | A#2 | **PITR** — เปิด managed PITR หรือ self-managed `archive_mode` + WAL archive (ดู [postgres-ha-และ-backup.md](./postgres-ha-และ-backup.md)) | ☐ |
| C6 | `github` | Branch protection บน `DEV`/`main`: require PR + status checks (CI) ผ่านก่อน merge | ☐ |
| C7 | `m-0-img`/`m-1-ds` | เริ่มเก็บรูปบริบทไทย + label ตาม [datasets/th-ppe-core-v1/README.md](../datasets/th-ppe-core-v1/README.md) | ☐ |

### Branch protection (GitHub UI หรือ `gh`)

Settings → Branches → Branch protection rule สำหรับ `DEV` (และ `main` ถ้ามี):

- Require a pull request before merging  
- Require status checks to pass (CI workflow)  
- Do not allow bypassing the above settings (จำกัด admin ตามนโยบายทีม)

```powershell
# ตัวอย่าง (ปรับชื่อ branch/checks ให้ตรง repo)
gh api repos/{owner}/{repo}/branches/DEV/protection -X PUT --input - <<'EOF'
{ "required_status_checks": { "strict": true, "contexts": ["CI"] },
  "enforce_admins": true,
  "required_pull_request_reviews": { "required_approving_review_count": 1 },
  "restrictions": null }
EOF
```

---

## E. อย่าเปิดลูกค้าถ้าขาด

1. Production + secrets + TLS  
2. น้ำหนัก `yolov8n` + `ivap_th_ppe_core_v1` บน worker  
3. กล้องลูกค้าเข้าถึงได้จาก worker  
4. Live + Events + แจ้งเตือนทดสอบจริง  
5. คู่มือ/runbook ภาษาไทยที่กรอกช่องทางติดต่อแล้ว  

---

*Artifact ใน repo เตรียม template + แผนรายสัปดาห์ — การติ๊ก deploy จริงอยู่ที่ทีม ops*
