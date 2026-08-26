# แผนปรับปรุงโค้ดก่อน Go-Live (SaaS PPE)

เอกสารนี้แปลง [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md) เป็น **งานพัฒนาโค้ด** แยกเฟส ระบุไฟล์/โมดูลที่คาดว่าจะแตะ และลำดับทำ

**ขอบเขต:** ลูกค้าแรก แพ็ก **TH PPE Core** (หมวก + เสื้อสะท้อน) — ไม่รวม Face / Data Integration / Analytics ขั้นสูง

**สถานะโค้ดปัจจุบัน (มิ.ย. 2569):** เส้นทางหลัก **มีครบ** (กล้อง → pipeline cascade → live → events → แจ้งเตือน) — ช่องว่างส่วนใหญ่คือ **การ provision tenant อัตโนมัติ**, **แม่แบบ pipeline**, **ตรวจสุขภาพโมเดล**, และ **UX เปิดใช้ครั้งแรก**

> **อัปเดต 2026-07-20 — Enterprise hardening (แผนคู่ขนาน) เสร็จ P0 ครบ + P1 หลัก:**
> token lifecycle/MFA/lockout, Postgres RLS, retention job, pipeline auto-resume +
> per-pipeline metrics, SLO + Grafana dashboard, E2E business flow, restore drill,
> PDPA package — สถานะรายข้อ + commit อยู่ที่
> [code-review-enterprise-checklist.md](./code-review-enterprise-checklist.md) หมวด 12
> และการ์ด `W-ENT` ใน Plan Kanban

---

## ภาพรวมเฟส

```mermaid
flowchart LR
  P1[Phase 1\nProvision + Preset\nP0]
  P2[Phase 2\nOnboarding UX\nP0]
  P3[Phase 3\nOps + Tests\nP1]
  P4[Phase 4\nSKU + Scale\nP2]
  P1 --> P2 --> P3
  P3 --> P4
```

| Phase | เป้า | ระยะโดยประมาณ |
|-------|------|----------------|
| **1** | ลูกค้าใหม่ได้โมเดล + สร้าง pipeline PPE ได้ใน &lt; 15 นาที | 1–2 สัปดาห์ |
| **2** | หน้าจอว่างชี้ขั้นตอน; ลดพลาดตั้งค่า | 1 สัปดาห์ |
| **3** | มั่นใจ deploy; smoke อัตโนมัติ | 1 สัปดาห์ |
| **4** | แพ็ก/แผนราคา; หลังลูกค้าแรก | ต่อเนื่อง |

---

## Phase 1 — Provision โมเดล + Pipeline Preset (P0)

### ปัญหาในโค้ดวันนี้

| ปัญหา | ผลกระทบ |
|--------|----------|
| `create_global_ai_model` ไม่ส่ง `company_id` → สร้างแถว**เฉพาะบริษัทที่มีอยู่แล้ว** | บริษัทใหม่หลัง promote ไม่มี `ivap_th_ppe_core_v1.pt` |
| `create_company` สร้างแค่ `Company` + `CompanySetting` + RBAC | ไม่มี AIModel / pipeline แม่แบบ |
| ไม่มี API “สร้าง pipeline จาก preset” | admin ต้องตั้ง cascade + `event_labels` มือ — พลาดบ่อย |
| ไม่มีการตรวจไฟล์ `.pt` บน `models_store` ตอน start | worker start แล้วค้าง / model หาย |

### 1.1 คอนฟิกแพลตฟอร์ม (แหล่งความจริงเดียว)

**งาน:** ไฟล์รายการโมเดลบังคับสำหรับแพ็ก PPE Starter

| รายการ | ไฟล์ที่แนะนำ |
|--------|----------------|
| รายการน้ำหนัก + path + algorithm | `backend/app/config/platform_models.py` หรือ `backend/config/platform_models.yaml` |
| ค่า env override path | `IVAP_TH_PPE_CORE_PATH`, `YOLOV8N_PATH` (default `/app/models_store/...`) |

```python
# ตัวอย่างโครงสร้าง (ไม่ใช่โค้ดจริงใน repo ยัง)
PLATFORM_MODEL_CATALOG = [
    {"key": "yolov8n", "name": "YOLOv8 Person", "file_path": "...", "model_type": "yolov8"},
    {"key": "th_ppe_core", "name": "IVAP TH PPE Core v1", "file_path": "...", "model_type": "yolov8", "algorithm_code": "safety_helmet"},
]
```

**DoD:** อ่านจากที่เดียว — script provision + health check + seed อ้างอิง catalog เดียวกัน

---

### 1.2 Provision AIModel เมื่อสร้างบริษัท

**งาน:** หลัง `create_company` เรียก provision โมเดลเริ่มต้น

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/app/services/tenant_provision_service.py` | **ใหม่** — `provision_starter_models(db, company_id)` |
| `backend/app/services/superadmin_service.py` | `create_company` → เรียก provision |
| `backend/tests/test_tenant_provision.py` | **ใหม่** — สร้าง company แล้วมี AIModel ตาม catalog |

**Logic:**

- สำหรับแต่ละรายการใน catalog: `INSERT ai_models` ถ้ายังไม่มีแถว `(company_id, file_path)` ซ้ำ
- ใช้ `is_ai_model_visible_in_ui` / `weight_file_exists_resolvable` — ข้ามหรือ mark ไม่พร้อมถ้าไฟล์หาย
- ไม่ทับแถวที่มี `file_path` เดิม (idempotent)

**ทางเลือก (ไม่แทน hook):** `backend/scripts/provision_tenant_ppe.py --company-id <uuid>` สำหรับ ops รันซ้ำ — **ควรมีทั้ง hook + script**

---

### 1.3 Pipeline preset (API + ไฟล์ JSON)

**งาน:** แม่แบบ `ai_config` มาตรฐาน TH PPE Core (ตาม [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md) §5.5)

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/app/data/pipeline_presets/th_ppe_core.json` | preset — `models_required`, `event_labels`, `cascade` metadata |
| `backend/app/services/pipeline_preset_service.py` | โหลด preset, resolve AIModel, สร้าง **`ai_config.models[]`** + `cascade.models[]` |
| `backend/app/api/v1/endpoints/pipelines.py` | `GET /pipelines/presets`, `POST /pipelines/from-preset` |
| `backend/app/schemas/vision_schema.py` | `PipelinePresetResponse`, `PipelineFromPresetCreate` |
| `backend/tests/test_pipeline_presets.py` | **ใหม่** |
| `backend/app/api/v1/api.py` | ลงทะเบียน route (ถ้าแยก router) |

**`POST /pipelines/from-preset` body (ตัวอย่าง):**

```json
{
  "preset_code": "th_ppe_core",
  "camera_id": "<uuid>",
  "name": "PPE — ทางเข้าโรงงาน",
  "model_id": "<primary model row — optional auto-pick>"
}
```

**Logic resolve:**

1. โหลด preset JSON  
2. จับคู่ `models_required[].catalog_key` กับ AIModel ของ tenant (ชื่อ catalog · **basename ไฟล์** · `algorithm_code`)  
3. สร้าง **`ai_config.models[]`** สำหรับ worker: `person_detection` + `safety_helmet` (`run_only_if_person_detected`)  
4. เก็บ `cascade.models[]` เป็น metadata (role + file_path)  
5. `validate_pipeline_ai_config` → `create_pipeline`  

**Worker:** pipeline เก่าที่มีแค่ `cascade.models[]` — `_expand_cascade_models_config()` ใน `pipeline_runner.py` แปลงก่อนโหลด

**DoD:** integration test สร้าง company → provision models → from-preset → start (mock redis) ผ่าน validation

---

### 1.4 Health: ตรวจน้ำหนักบน disk

**งาน:** superadmin / deploy รู้ก่อนลูกค้าใช้ว่าไฟล์หาย

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/app/services/platform_model_health.py` | **ใหม่** — scan catalog vs `MODELS_STORE_DIR` |
| `backend/app/api/v1/endpoints/health.py` หรือ `superadmin.py` | `GET /superadmin/platform-models/health` หรือขยาย `/health/detailed` |
| `frontend/.../superadmin/observability` หรือ `global-models` | แสดงตาราง พร้อมใช้ / ไฟล์หาย (P1 UI) |

**DoD:** เรียก endpoint แล้วเห็น `yolov8n.pt` + `ivap_th_ppe_core_v1.pt` missing/ok

---

### 1.5 Sync โมเดลให้บริษัทเก่า (ครั้งเดียว)

**งาน:** migration script ไม่ใช่ Alembic schema — รันหลัง deploy โมเดลใหม่

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/scripts/sync_platform_models.py` | loop companies → `provision_starter_models` |

---

## Phase 2 — Onboarding UX ฝั่ง Frontend (P0) - [เสร็จสิ้น W3]

### ปัญหาในโค้ดวันนี้

| ปัญหา | ผลกระทบ |
|--------|----------|
| หน้าว่าง (กล้อง/pipeline) ไม่ชี้ลำดับ | ลูกค้าแรกหลง |
| สร้าง pipeline ต้องรู้ cascade + event_labels | ใช้เวลา + พลาด |
| ยังไม่ทดแจ้งเตือน → คิดว่าระบบเสีย | |
| `feature_overrides` / `plan_tier` มีใน DB **แต่ไม่ใช้ใน UI** | ขายแพ็กเล็กยาก |

### 2.1 ปุ่ม “สร้าง Pipeline PPE (แม่แบบ)”

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `frontend/src/app/core/services/pipeline.service.ts` | `listPresets()`, `createFromPreset(body)` |
| `frontend/src/app/core/models/` | types สำหรับ preset |
| `frontend/src/app/features/pipelines/pipeline-list.component.ts/html` | ปุ่มใน empty state + page toolbar |
| `assets/i18n/th.json`, `en.json` | `PIPELINES.CREATE_FROM_PRESET`, `PIPELINES.PRESET_TH_PPE_*` |

**Flow:** กดปุ่ม → เลือกกล้อง (ถ้ายังไม่มี `camera_id` ใน query) → เรียก API → เปิด dialog แก้ ROI (optional `focusRoi`) → save

---

### 2.2 Setup checklist (tenant — แบนเนอร์)

**งาน:** แบนเนอร์ด้านบน dashboard หรือ pipelines จนกว่าครบ 4 ขั้น

| ขั้น | ตรวจจาก |
|------|----------|
| มี location | `locationService.list().length` |
| มีกล้อง + ping ผ่านอย่างน้อย 1 | `cameraService.list()` + ping |
| มี pipeline running | `pipelineService.list()` summary.running |
| ทดแจ้งเตือนแล้ว | `settingService.get()` — channel เปิด + test สำเร็จ (เก็บ flag ใน localStorage หรือ company meta P2) |

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `frontend/src/app/shared/components/setup-checklist/` | **ใหม่** component |
| `frontend/src/app/features/pipelines/pipeline-list.component.html` | `<app-setup-checklist>` |
| หรือ `tenant-layout` | แสดงครั้งแรกหลัง login |

**DoD:** company_admin ใหม่เห็น checklist ภาษาไทย; คลิกแต่ละขั้นไป route ถูก

---

### 2.3 Empty states ที่เชื่อม preset

| หน้า | งาน |
|------|-----|
| `/app/cameras/list` | empty → “เพิ่มกล้องแรก” + ลิงก์คู่มือ |
| `/app/pipelines` | empty → “สร้างจากแม่แบบ TH PPE” + “สร้างเอง” |
| `/app/settings/notifications` | banner ถ้ายังไม่มี LINE/webhook |

ใช้ `<app-empty-state>` ที่มีอยู่ — เพิ่ม projected actions

---

### 2.4 ซ่อนเมนูที่ไม่ขาย (Starter SKU)

**งาน:** ใช้ `company.plan_tier` หรือ `feature_overrides` จาก `GET /auth/me` หรือ company profile

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/app/schemas/user_schema.py` / `auth` me | ส่ง `plan_tier` + `feature_overrides` (ถ้ายังไม่มี) |
| `frontend/src/app/layouts/tenant-layout/tenant-layout.component.ts` | กรอง nav: ซ่อน face-monitor, ai-studio training, integration สำหรับ `plan_tier === 'ppe_starter'` |
| `frontend/src/app/core/constants/nav-features.ts` | **ใหม่** — map route → feature key |

**ค่าเริ่มต้นลูกค้าแรก:** `plan_tier: "ppe_starter"` ตอน `create_company` (แก้ schema default หรือ superadmin form)

---

### 2.5 Pipeline dialog — โหลด preset เป็น draft

**สถานะ:** **defer** — ทางเลือก Phase 2; เส้นทาง go-live ที่ใช้จริงคือ list toolbar **สร้างจากเทมเพลต** → `PresetCameraSelectDialog` → `POST /from-preset` → เปิด dialog โฟกัส ROI

**งาน (ทางเลือก):** ใน dialog สร้างใหม่ มี dropdown “แม่แบบ” ที่ patch `cascadeRows` + alerts จาก preset (ไม่ต้อง round-trip API ถ้ายังไม่มีกล้อง)

| ไฟล์ | `pipeline-dialog.component.ts` |
|------|-------------------------------|

---

## Phase 3 — ความน่าเชื่อถือ + ทดสอบ (P1) - [เสร็จสิ้น W4]

### 3.1 Backend tests เพิ่ม

| Test file | ครอบคลุม |
|-----------|-----------|
| `test_tenant_provision.py` | company → models |
| `test_pipeline_presets.py` | preset validation + from-preset |
| `test_platform_model_health.py` | missing file reporting |
| `test_pipelines.py` (ขยาย) | `event_labels` + mock detection path ถ้ามี worker unit |

รันก่อน release: `pytest -q` (เป้า ~440 + tests ใหม่)

---

### 3.2 Smoke script (CLI)

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `backend/scripts/smoke_go_live.py` | login → health → platform models (`all_healthy`) → **`--ppe-flow`**: preset + start + ตรวจ `models[]` + stop/restart + poll events |

ใช้ใน runbook หลัง deploy — ไม่จำเป็นต้องอยู่ใน CI แรก

---

### 3.3 CI (ขยายเล็กน้อย)

| งาน | ไฟล์ |
|------|------|
| รัน tests ใหม่ใน job เดิม | `.github/workflows/ci.yml` |
| (P2) Frontend `ng build` มีอยู่แล้ว — เพิ่ม `npm run lint` ถ้ามี config |

---

### 3.4 Observability ขั้นต่ำ

| งาน | หมายเหตุ |
|------|----------|
| Grafana dashboard: worker queue depth, pipeline running count | มี Prometheus แล้ว — เพิ่ม panel JSON ใน `grafana/` (P1) |
| Log alert: `PIPELINE_ERROR` rate | นอก repo (Loki/Cloud) — ระบุใน runbook |

**โค้ด (ถ้าทำใน repo):** metric gauge `ivap_pipelines_running` — ตรวจว่ามีใน `metrics.py` แล้วหรือยัง

---

### 3.5 Quota เริ่มต้นสำหรับลูกค้า SaaS

| ไฟล์ | การเปลี่ยน |
|------|------------|
| `superadmin_service.create_company` | ตั้ง `max_cameras`, `max_pipelines`, `max_concurrent_running_pipelines` ตามแพ็ก Starter |
| `CompanyCreate` / superadmin UI | ให้แก้ quota ตอนสร้างบริษัท |

**ค่าแนะนำ Starter:** cameras 16, pipelines 16, concurrent running 4 (ปรับตามสัญญา)

---

## Phase 4 — หลังลูกค้าแรก (P2)

> **สถานะโค้ด (ส.ค. 2569):** รายการด้านล่างส่วนใหญ่ **ทำในโค้ดแล้ว** — เหลืองานนอกโค้ด (ops/prod) และแพ็ก Plus หลังเทรนโมเดลใหม่

| งาน | เหตุผล | สถานะ |
|------|--------|--------|
| E2E Playwright (`business-flow`) — login → preset pipeline → mock stream | regression | ✅ ทำแล้ว |
| `POST /companies/{id}/clone-from-template` — clone ทั้ง pipelines จากบริษัท Template | onboarding เร็ว | ✅ ทำแล้ว |
| Wire `feature_overrides` กับ `SystemFeaturesService` ระดับ tenant | ขาย add-on | ✅ ทำแล้ว |
| Retention policy UI ใน Settings | ลูกค้าถามระยะเก็บ | ✅ ทำแล้ว |
| แพ็ก Plus preset `th_ppe_plus.json` | หลังเทรน v2 | ⏳ JSON + `catalog_ready=false` ใน UI/API; น้ำหนัก/catalog รอเทรน |
| Pin PyTorch ใน worker Dockerfile | เสถียรภาพ build | ✅ ทำแล้ว |

---

## สิ่งที่ **ไม่** ควรทำก่อนลูกค้าแรก (กันขอบเขตบาน)

- เปิด Kafka / ClickHouse / Triton เพราะ marketing  
- Refactor `pipeline_runner` แบบใหญ่  
- หน้า onboarding แยก 10 step wizard เต็มรูปแบบ (checklist + preset พอ)  
- Fine-tune UI ทุกหน้า superadmin  
- แยก microservice  

---

## แผนที่โมดูล (อ้างอิงเร็ว)

```
backend/
  app/config/platform_models.py          [ใหม่] Phase 1
  app/data/pipeline_presets/*.json       [ใหม่] Phase 1
  app/services/tenant_provision_service.py
  app/services/pipeline_preset_service.py
  app/services/platform_model_health.py
  app/api/v1/endpoints/pipelines.py      [ขยาย]
  scripts/provision_tenant_ppe.py
  scripts/sync_platform_models.py
  tests/test_tenant_provision.py
  tests/test_pipeline_presets.py

frontend/
  app/core/services/pipeline.service.ts
  app/shared/components/setup-checklist/
  app/features/pipelines/pipeline-list.*
  app/layouts/tenant-layout/             [nav filter]
  assets/i18n/th.json, en.json
```

---

## ลำดับทำงานรายสัปดาห์ (แนะนำ)

| สัปดาห์ | Deliverable |
|---------|-------------|
| **W1** | 1.1 catalog + 1.2 provision hook + 1.5 sync script + tests |
| **W2** | 1.3 preset API + 2.1 ปุ่ม preset UI + 1.4 health endpoint |
| **W3** | 2.2 checklist + 2.3 empty states + 2.4 nav SKU + 3.5 quota |
| **W4** | 3.2 smoke script + soak 24h + แก้ bug จากลูกค้า pilot ภายใน |

คู่กับงาน **นอกโค้ด** (เทรนโมเดล, TLS, คู่มือลูกค้า): [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md), [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md)

---

## Definition of Done — โค้ด “พร้อมลูกค้าแรก”

> **อัปเดต ส.ค. 2569:** DoD ด้านโค้ดปิดแล้ว — checkbox ด้านล่างสะท้อนสถานะจริง (เหลือ smoke บน staging/prod + กล้องจริง)

- [x] สร้าง Company ใหม่ → มี AIModel PPE + yolov8n อัตโนมัติ (หรือ script 1 คำสั่ง)  
- [x] สร้าง pipeline จาก preset `th_ppe_core` ผ่าน UI ได้ภายใน 3 คลิกหลังมีกล้อง  
- [x] Health บอกชัดว่าไฟล์ `.pt` หายก่อน start pipeline  
- [x] Setup checklist ภาษาไทยบนหน้า pipelines/dashboard  
- [x] Nav ซ่อนฟีเจอร์นอกแพ็ก Starter  
- [x] pytest + `ng build` ผ่านใน CI  
- [ ] Smoke script ผ่านบน **staging/prod** ที่มี GPU + กล้องทดสอบ (ops — ไม่ใช่ช่องว่างโค้ด)  

---

*เอกสารนี้เป็นแผนพัฒนา — อัปเดตสถานะงานใน Plan Hub (`docs/plan-hub/kanban-data.json`) และตารางใน PR ตามทีม*
