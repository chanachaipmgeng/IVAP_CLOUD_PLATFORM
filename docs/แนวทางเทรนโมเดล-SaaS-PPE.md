# แนวทางเทรนโมเดล PPE แบบขั้นตอน (SaaS บน IVAP)

เอกสารนี้สำหรับทีมผู้ให้บริการ IVAP ที่ขาย **SaaS ตรวจ PPE / ความปลอดภัยในงาน** โดยลูกค้าแต่ละรายเป็น tenant (`company_id`) บนแพลตฟอร์มเดียว — ไม่ส่งไฟล์ `.pt` ให้ลูกค้าติดตั้งเอง

**อัปเดต:** ส.ค. 2569  
**ที่เกี่ยวข้อง:** [เอกสารนำเสนอ-หลักการทำงาน.md](./เอกสารนำเสนอ-หลักการทำงาน.md) §5 · [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) §4 · [สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md) (งานเทรนค้าง) · [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) (AI Studio promote)

---

## 1. เป้าหมายและขอบเขต

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **เป้าหมาย** | มีชุดโมเดล + pipeline ตัวอย่างพร้อมเปิด tenant ใหม่และขายแพ็กได้เป็นขั้น |
| **ตลาดหลัก** | ประเทศไทย — โรงงาน คลังสินค้า ก่อสร้าง งานที่สูง |
| **ไม่รวมในเอกสารนี้** | Face recognition (InsightFace แยก — ดู [คู่มือ-Face-Recognition.md](./คู่มือ-Face-Recognition.md)) · แพ็ก Fire/Smoke (ขั้นภายหลัง แยก roadmap) |

### 1.1 ข้อจำกัดทางการตลาด (สำคัญ)

ระบบ IVAP เป็น **เครื่องมือช่วยตรวจและแจ้งเตือน** — ไม่แทนการตรวจ OSH ของเจ้าหน้าที่ความปลอดภัย 100%  
เอกสารขายและสัญญา SaaS ควรระบุ: ความแม่นยำขึ้นกับกล้อง แสง มุมมอง และการปรับ threshold / ROI ต่อไซต์

---

## 2. โมเดลบน IVAP ทำงานอย่างไร (สำหรับ SaaS)

```mermaid
flowchart TB
  subgraph platform [แพลตฟอร์ม — ผู้ให้บริการ]
    GM["Global / Template AIModel\nน้ำหนัก .pt ใน models_store"]
    DEMO["Pipeline ตัวอย่าง\nai_config.models[]"]
  end
  subgraph tenant [ลูกค้า SaaS — แต่ละ company]
    CAM[กล้อง]
    PL[Pipeline คัดลอก/ปรับจาก template]
    EVT[Event + แจ้งเตือน]
  end
  subgraph catalog [แคตตาล็อกคงที่]
    ALG["algorithm_definitions\nหมวด safety_ppe"]
  end
  GM --> PL
  DEMO --> PL
  ALG --> PL
  CAM --> PL --> EVT
```

| ชั้น | ใน IVAP | ใครดูแล (SaaS) |
|------|---------|----------------|
| **Algorithm** | `algorithm_definitions` (เช่น `safety_helmet`) | ใช้ของระบบ — seed 119 รายการ |
| **AI Model** | `ai_models` + ไฟล์ `/app/models_store/*.pt` | **Superadmin** อัปโหลด/ promote เป็นน้ำหนักแพลตฟอร์ม หรือ clone ต่อบริษัท demo |
| **Pipeline** | `pipelines.ai_config` | Template ให้ลูกค้า copy — ลูกค้าแก้ ROI / threshold / ช่องแจ้งเตือน |

**หลักการขาย:** ลูกค้าซื้อ **การใช้งาน pipeline + แจ้งเตือน** ไม่ซื้อไฟล์น้ำหนัก — น้ำหนักอยู่ที่ผู้ให้บริการ mount บน worker

---

## 3. แผนขั้น (Roadmap) สรุป

| ขั้น | ชื่อแพ็ก | สถานะเป้าหมาย | โมเดลที่เทรน | เปิดขาย SaaS |
|------|----------|----------------|--------------|--------------|
| **0** | เตรียมแพลตฟอร์ม | ✅ พร้อมเทรน | — | — |
| **1** | **TH PPE Core** | ✅ v1 promote แล้ว (job `092bb62c`) | class จริง: `helmet`, `head`, `vest` — แจ้ง `head`; เป้าหมาย v2: `no_helmet`/`no_vest` | แพ็ก Starter |
| **2** | **TH PPE Plus** | ⏳ backlog | + ถุงมือ / หน้ากาก | แพ็ก Pro |
| **3** | **TH PPE Site** | ⏳ backlog | safety harness | แพ็ก Site / Add-on |
| **4** | **Fine-tune ต่อลูกค้า** | ⏳ backlog | dataset ไซต์ลูกค้า → `custom_*` ของ tenant | ราคาโครงการ |
| **5** | แพ็กเสริม (ทางเลือก) | ⏳ backlog | work_cap, chef_hat, ฯลฯ | แยก SKU |

```mermaid
gantt
  title แผนเทรนโดยประมาณ (ปรับตามทีมและ GPU)
  dateFormat YYYY-MM
  section เตรียม
    ขั้น 0 เก็บรูป + มาตรฐาน label     :p0, 2026-06, 2M
  section MVP
    ขั้น 1 TH PPE Core เทรน+promote   :p1, after p0, 1M
    Demo pipeline + ทดสอบไซต์จริง      :p1b, after p1, 1M
  section ขยาย
    ขั้น 2 Plus                        :p2, after p1b, 2M
    ขั้น 3 Site harness                :p3, after p2, 2M
  section Enterprise
    ขั้น 4 ต่อลูกค้า                   :p4, after p3, 3M
```

---

## 4. ขั้น 0 — เตรียมแพลตฟอร์ม (ก่อนเทรนขาย)

### 4.1 สิ่งที่ต้องพร้อม

- [ ] Docker worker + **training-worker** + GPU (หรือแผน cloud GPU)
- [ ] โฟลเดอร์ `models/` บน host mount เป็น `/app/models_store`
- [ ] Seed algorithms: `python -m scripts.seed_algorithms` (มีหมวด `safety_ppe` 14 รายการ)
- [ ] บัญชี **superadmin** สำหรับอัปโหลดน้ำหนักระดับแพลตฟอร์ม (`POST /superadmin/models` หรือ promote แล้วจัดการ path)
- [ ] นโยบายตั้งชื่อไฟล์และเวอร์ชัน (ดู §8)

### 4.2 มาตรฐาน Dataset (ใช้ทุกขั้น)

| รายการ | กำหนด |
|--------|--------|
| **รูปแบบ** | YOLO bbox — อัปโหลดผ่าน AI Studio → Datasets (รองรับ ZIP COCO/CVAT ฯลฯ) |
| **Split** | ต้องมีชุด **valid** (ระบบเตือนถ้าไม่มี — ดู metrics mAP ไม่ครบ) |
| **ชื่อ class** | ภาษาอังกฤษตัวพิมพ์เล็ก snake_case — **ห้ามเปลี่ยนชื่อกลางทาง** หลังมี pipeline ลูกค้า |
| **เก็บแยก dataset** | หนึ่ง dataset ต่อขั้น/ต่อเวอร์ชัน เช่น `th-ppe-core-v1` |
| **category** (ฟิลด์ dataset) | `safety_ppe` / `th-construction` ฯลฯ เพื่อค้นหาในองค์กร |

### 4.3 ข้อมูลที่ควรเก็บให้ครบ (บริบทไทย)

- กลางวันแดดจัด / ฝน / โรงงานมีแสงประดิษฐ์ / กลางคืน
- หมวกนิรภัยหลายสี (ขาว เหลือง แดง น้ำเงิน) · **แยก label** หมวกกันน็อค vs หมวกนิรภัย
- เสื้อสะท้อนเก่า/ใหม่ สีส้ม เหลือง เขียว
- คนหลายสีผิว · ถือของบังตัว · หลายคนในภาพ
- **Hard negative:** หมวกวางพื้น, แสงย้อน, ป้ายสะท้อน, คนไกลมาก

### 4.4 เป้าขั้นต่ำจำนวนรูป (แนวทาง ไม่ใช่กฎหมาย)

| Class สำคัญ | เป้าเริ่มต้น (train+valid รวม) |
|-------------|-------------------------------|
| `no_helmet`, `no_vest` | 500–2,000+ ต่อ class |
| `helmet`, `vest` (positive) | 300–1,000+ |
| Hard negative / สถานการณ์ยาก | 200+ |

---

## 5. ขั้น 1 — TH PPE Core (MVP ขาย Starter)

### 5.1 วัตถุประสงค์

โมเดลเดียวตรวจ **ไม่สวมหมวกนิรภัย** และ **ไม่สวมเสื้อสะท้อน** ในสภาพแวดล้อมไทย — ใช้กับ pipeline cascade มาตรฐาน

### 5.2 Class ที่กำหนด (Dataset `th-ppe-core-v1`)

| Class | ความหมาย | แจ้งเตือนเมื่อ detect |
|-------|----------|------------------------|
| `helmet` | สวมหมวกนิรภัย | ไม่แจ้ง (หรือใช้ exclude ใน pipeline) |
| `no_helmet` | ไม่สวมหมวก | ใช่ → `safety_helmet` |
| `vest` | สวมเสื้อสะท้อน | ไม่แจ้ง |
| `no_vest` | ไม่สวมเสื้อสะท้อน | ใช่ → `reflective_vest` |
| `motorcycle_helmet` | (แนะนำ) หมวกกันน็อค | ไม่นับเป็นหมวกนิรภัย — ลด false positive |

> **ทางเลือก:** ไม่ใส่ `person` ในโมเดลนี้ — ใช้ `yolov8n.pt` ของระบบในขั้น cascade แทน (แนะนำ)

### 5.3 การเทรน (AI Studio → Training)

| พารามิเตอร์ | แนะนำขั้น 1 |
|-------------|-------------|
| **Dataset** | `th-ppe-core-v1` |
| **base_model** | `yolov8n.pt` (เร็ว, ขาย Starter) หรือ `yolov8s.pt` (แม่นกว่า, ขายราคาสูงขึ้น) |
| **epochs** | 80–150 (ดู validation curve) |
| **imgsz** | 640 (กล้องมุมไกลอาจลอง 1280 ในรอบ v2) |
| **device** | GPU บน registry ของ ai-core เมื่อ `AI_CORE_TRAIN=true` (`TRAIN_BACKEND=ultralytics`) |
| **dataset version** | เลือกสแนปช็อตในไดอะล็อกเทรน ค่าเริ่มคือเวอร์ชันล่าสุด |
| **classes** | แก้ชื่อคลาสในไดอะล็อกได้ ระบบบันทึกลง `data.yaml` แล้วแช่ไว้กับงาน |

### 5.4 หลังเทรนสำเร็จ — Promote

1. เปิด **AI Studio → Training → รายละเอียดงาน**
2. ตรวจ metrics (mAP, per-class) — เน้น recall ของ `no_helmet` / `no_vest`
3. กด **Promote** — รายการคลาสของโมเดลถูกบันทึกและแสดงที่หน้าโมเดล, รายละเอียดงานเทรน และ Playground ตั้งค่าประมาณ:

| ฟิลด์ | ค่าแนะนำ |
|-------|----------|
| **name** | `IVAP TH PPE Core v1` |
| **algorithm_code** | `safety_helmet` (หลัก — รองรับ Algorithm Store) |
| **model_type** | `yolov8` |
| **version** | `1.0.0` |

4. จัดเก็บไฟล์บน `models_store` — ชื่อสม่ำเสมอ เช่น `ivap_th_ppe_core_v1.pt` (อาจ rename หลัง promote ผ่าน superadmin upload/versioning)

### 5.5 Pipeline ตัวอย่าง (Template SaaS)

**แหล่งความจริงใน repo:** `backend/app/data/pipeline_presets/th_ppe_core.json` + `POST /api/v1/pipelines/from-preset` สร้าง **`ai_config.models[]`** ให้ worker (ไม่ใช่แค่ metadata ใน `cascade.models[]`)

**โมเดล promote แล้ว (มิ.ย. 2569):** job `092bb62c` → `ivap_th_ppe_core_v1.pt` — class **`helmet`, `head`, `vest`**

```json
{
  "target_fps": 12,
  "ai_fps": 6,
  "bbox_overlay": true,
  "models": [
    {
      "algorithm_code": "person_detection",
      "model_type": "yolov8",
      "model_path": "/app/models_store/yolov8n.pt",
      "confidence": 0.55
    },
    {
      "algorithm_code": "safety_helmet",
      "model_type": "yolov8",
      "model_path": "/app/models_store/ivap_th_ppe_core_v1.pt",
      "confidence": 0.65,
      "condition": "run_only_if_person_detected"
    }
  ],
  "event_label_mode": "include",
  "event_labels": ["head"]
}
```

| การตั้งค่า | เหตุผล |
|-----------|--------|
| `run_only_if_person_detected` | ลดแจ้งเตือนเมื่อไม่มีคนในภาพ |
| `event_label_mode: include` + `["head"]` | **สอดคล้องโมเดล v1 ปัจจุบัน** — `head` เป็น proxy “ไม่ใส่หมวก” |
| เป้าหมายหลังเทรน `datasets/th-ppe-core-v1` | เปลี่ยนเป็น `["no_helmet", "no_vest"]` เมื่อ class ใน .pt ครบ |
| `bbox_overlay: true` | บังคับใน IVAP — overlay ฝั่ง client |

**Bootstrap น้ำหนัก:**

```powershell
.\scripts\bootstrap-ppe-models.ps1
.\scripts\bootstrap-ppe-models.ps1 -InstallPpeCore path\to\best.pt
docker compose exec api python -m scripts.sync_platform_models
```

### 5.6 เกณฑ์รับขั้น 1 (พร้อมขาย Starter)

- [ ] ทดสอบ **≥ 3 สถานการณ์** (กลางแจ้ง / ในอาคาร / กลางคืน) กล้องจริงอย่างน้อย 2 มุม
- [ ] False alarm ยอมรับได้ต่อวันต่อกล้อง (กำหนด KPI ภายในทีม เช่น &lt; N ครั้ง/วัน หลังจูน ROI)
- [ ] มี **เอกสารลูกค้า 1 หน้า**: วิธีเปิด pipeline, ตั้ง LINE/Webhook, ความหมาย event
- [ ] Superadmin ตรวจสถานะ **AI Models → พร้อมใช้** (ไฟล์ไม่หายบน worker)

### 5.7 แพ็ก SaaS ที่เสนอขาย (ตัวอย่าง)

| แพ็ก | รวม | ไม่รวม |
|------|-----|--------|
| **Starter** | Pipeline template Core · กล้อง X สาย · แจ้งเตือน 2 ช่องทาง | Fine-tune ต่อไซต์ · Harness |
| **ราคา add-on** | กล้องเพิ่ม · เก็บ event นานขึ้น · Analytics export | — |

---

## 6. ขั้น 2 — TH PPE Plus

### 6.1 วัตถุประสงค์

เพิ่ม **ถุงมือ** และ/หรือ **หน้ากาก** สำหรับโรงงานอาหาร อิเล็กทรอนิกส์ ห้องปฏิบัติการ

### 6.2 ทางเลือกการเทรน

| แนวทาง | เมื่อใช้ | หมายเหตุ |
|--------|---------|----------|
| **A. ขยาย dataset เดิม → v2** | class ใหม่ปรากฏในภาพเดิมกับหมวก/เสื้อ | Promote เป็น `IVAP TH PPE Core v2` — อัปเดต `model_path` ใน template |
| **B. โมเดลแยก Plus** | ลูกค้าบางรายไม่ต้องการ mask | Pipeline เพิ่มแถว `mask_recognition` |

### 6.3 Class เพิ่ม (ตัวอย่าง)

| Class | algorithm ที่ผูกใน pipeline |
|-------|------------------------------|
| `gloves` / `no_gloves` | `insulating_gloves` (หรือ custom label ถุงมือทั่วไป) |
| `mask` / `no_mask` | `mask_recognition` |

### 6.4 เกณฑ์รับขั้น 2

- [ ] ทดสอบแยกจาก Core — ไม่ทำให้ recall หมวก/เสื้อแย่ลง &gt; 5% (เทียบ v1)
- [ ] อัปเดต template + หน้า Algorithm Store ว่า “รองรับ Plus”

---

## 7. ขั้น 3 — TH PPE Site (งานที่สูง)

### 7.1 วัตถุประสงค์

ตรวจ **เข็มขัดนิรภัย** (`safety_harness`) — ก่อสร้าง งานบนหลังคา โซลาร์

### 7.2 Dataset แยก (`th-ppe-harness-v1`)

- ภาพมุมสูง / มุมข้าง · คนมีสาย harness ชัด vs ไม่มี
- ข้อมูลยาก: คนอยู่ไกล · บังบางส่วน

### 7.3 Promote & Pipeline

| ฟิลด์ | ค่า |
|-------|-----|
| **name** | `IVAP TH PPE Harness v1` |
| **algorithm_code** | `safety_harness` |

เพิ่มแถวใน `ai_config.models[]` — มักใช้ `run_only_if_person_detected` + `event_labels: ["no_harness"]` (ตาม label ที่ train)

### 7.4 แพ็ก SaaS

ขายเป็น **Add-on Site** — ไม่บังคับใน Starter/Pro

---

## 8. การตั้งชื่อและเวอร์ชัน (มาตรฐานแพลตฟอร์ม)

| ประเภท | รูปแบบ | ตัวอย่าง |
|--------|--------|----------|
| ไฟล์น้ำหนัก | `ivap_th_{ชื่อแพ็ก}_v{major}.pt` | `ivap_th_ppe_core_v1.pt` |
| ชื่อใน UI | `IVAP TH PPE Core v1` | |
| Dataset | `th-ppe-{แพ็ก}-v{major}` | `th-ppe-core-v1` |
| Training job | บันทึกใน description ว่าเป็นแพ็กใด | |

**การอัปเดตเวอร์ชัน**

- แก้ไขเล็กน้อย (ข้อมูลเพิ่ม) → v1.1 เทรนต่อจาก weights เดิม (resume / base เป็นไฟล์ v1)
- เปลี่ยน class หรือ label schema → **v2** + อัปเดต pipeline template และแจ้งลูกค้า

ใช้ **`ai_model_versions`** + rollback ของ IVAP เมื่อ deploy แล้วมีปัญหา

---

## 9. ขั้น 4 — Fine-tune ต่อลูกค้า (Enterprise)

### 9.1 เมื่อไหร่เสนอ

- ลูกค้าขนาดใหญ่ ชุด uniform / หมวกเฉพาะ / มุมกล้องผิดปกติ
- False alarm สูงหลังใช้ Core ครบ ROI + threshold แล้ว

### 9.2 ขั้นตอน

1. สร้าง **Dataset ภายใต้ `company_id` ลูกค้า** (ไม่ปนกับแพลตฟอร์ม)
2. เทรน → promote → `AIModel` ของ tenant นั้น
3. Pipeline ลูกค้าใช้ `model_path` เฉพาะบริษัท — **ไม่กระทบ tenant อื่น**

### 9.3 สัญญา SaaS

- แยกค่า **setup + เทรนรอบแรก** กับ **ค่าบำรุงรายเดือน**
- กำหนดว่าข้อมูลรูปเป็นของลูกค้า / นโยบายลบหลังยกเลิกสัญญา

---

## 10. ขั้น 5 — แพ็กเฉพาะทาง (ทำเมื่อมี demand)

อ้างอิง algorithm ในระบบ (`seed_algorithms.py` หมวด `safety_ppe`):

| algorithm_code | ตลาดไทยที่เหมาะ | หมายเหตุ |
|----------------|-----------------|----------|
| `work_cap` | โรงงานอาหาร GMP | dataset แยก |
| `chef_hat` | ครัว central kitchen | |
| `black_safety_helmet` | เหมือง / งานทางรถไฟ | |
| `goggles_faceshield` | งานเชื่อม / สารเคมี | |
| `workwear` | ชุดฟอร์มโรงงานเฉพาะ | มักต้อง fine-tune ต่อลูกค้า |

**อย่าเทรนล่วงหน้า** จนกว่าจะมีสัญญาหรือ pilot ที่จ่ายค่าพัฒนา dataset

---

## 11. สิ่งที่ไม่ต้องเทรน (ใช้ของระบบ)

| งาน | ใช้ |
|-----|-----|
| ตรวจว่ามีคนในภาพ | `yolov8n.pt` + `person_detection` |
| ควัน / ไฟ (แพ็กอื่น) | `smoke_detection.pt` / `fire` models ใน seed |
| ใบหน้า / พนักงาน | InsightFace `buffalo_l` + enroll |

---

## 12. Checklist เปิด tenant ลูกค้า SaaS ใหม่

หลังขั้น 1 พร้อมแล้ว ใช้รายการนี้ทุกครั้ง:

- [ ] สร้าง Company + admin
- [ ] ติดตั้งกล้อง + ทด ping
- [ ] Duplicate pipeline จาก **Template TH PPE Core**
- [ ] ปรับ ROI ต่อกล้อง (dialog pipeline ขั้น 3)
- [ ] ตั้ง **Notifications** (LINE / Email / Webhook)
- [ ] ทดสอบ live 24 ชม. อย่างน้อย 1 วันทำการ
- [ ] ส่งมอบเอกสารลูกค้า + ช่องทาง support

---

## 13. แผนที่ Algorithm ↔ Class ↔ แพ็กขาย

| แพ็ก SaaS | algorithm หลักใน pipeline | class ที่ train (ตัวอย่าง) |
|-----------|---------------------------|----------------------------|
| Starter Core | `safety_helmet` (cascade) | **v1 ปัจจุบัน:** `helmet`, `head`, `vest` · event `head` · **เป้าหมาย:** `no_helmet`, `no_vest` |
| Pro Plus | + `mask_recognition`, `insulating_gloves` | `no_mask`, `no_gloves` |
| Site | `safety_harness` | `no_harness` |
| Enterprise | ตามสัญญา | ตามลูกค้า |

---

## 14. เอกสารและลิงก์ภายใน

| เอกสาร | ใช้ทำอะไร |
|--------|-----------|
| [เอกสารนำเสนอ-หลักการทำงาน.md](./เอกสารนำเสนอ-หลักการทำงาน.md) | อธิบาย 3 ชั้น Algorithm / Model / Pipeline ให้ลูกค้า |
| [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | ROI, `event_label_mode`, แจ้งเตือน |
| [ไปป์ไลน์-UX-และ-ROI.md](./ไปป์ไลน์-UX-และ-ROI.md) | duplicate pipeline, bulk |
| [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) | `POST /ai-studio/train/{id}/promote` |
| [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) | mount `models/`, training-worker GPU |

---

## 15. สรุปสำหรับผู้บริหาร

1. **ขาย SaaS = ขาย pipeline + บริการ** โมเดลเป็น IP บนแพลตฟอร์ม  
2. **เริ่มที่ขั้น 1 TH PPE Core เท่านั้น** จนกว่าจะผ่านเกณฑ์ไซต์จริง  
3. **ขั้น 2–3** ขยายรายได้แบบ Pro / Add-on  
4. **ขั้น 4** รายได้สูง แต่ใช้ทรัพยากรทีมมาก — แยกราคา  
5. เก็บ dataset ไทยต่อเนื่อง — เป็นสินทรัพย์หลักที่คู่แข่งลอกยาก

---

*เอกสารนี้เป็นแนวทางภายใน — ปรับตารางเวลาและ KPI ตามขนาดทีมและ GPU ที่มีจริง*
