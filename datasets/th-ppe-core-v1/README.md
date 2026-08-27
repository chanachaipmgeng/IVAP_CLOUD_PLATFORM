# Dataset `th-ppe-core-v1` — TH PPE Core (Starter)

แพ็ก MVP สำหรับเทรนโมเดล **IVAP TH PPE Core v1** (`ivap_th_ppe_core_v1.pt`)

## โครงสร้าง

```
th-ppe-core-v1/
  data.yaml
  train/images/   train/labels/
  valid/images/   valid/labels/
```

- รูปและ label ใช้ชื่อไฟล์เดียวกัน (`.jpg` + `.txt`)
- Split **valid** บังคับ — ระบบเตือนถ้าไม่มี (ดู metrics mAP)

## Class (ห้ามเปลี่ยนชื่อหลัง go-live)

| Class | ความหมาย |
|-------|----------|
| `helmet` | สวมหมวกนิรภัย |
| `no_helmet` | ไม่สวมหมวก → แจ้งเตือน |
| `vest` | สวมเสื้อสะท้อน |
| `no_vest` | ไม่สวมเสื้อสะท้อน → แจ้งเตือน |
| `motorcycle_helmet` | หมวกกันน็อค (ไม่นับเป็นหมวกนิรภัย) |

## เป้าจำนวนรูป (แนวทาง)

| Class | เป้า (train+valid) |
|-------|-------------------|
| `no_helmet`, `no_vest` | 500–2,000+ ต่อ class |
| `helmet`, `vest` | 300–1,000+ |
| Hard negative | 200+ |

## บริบทไทยที่ควรเก็บ (m-0-img)

- กลางวันแดด / ฝน / แสงโรงงาน / กลางคืน
- หมวกหลายสี · เสื้อสะท้อนเก่า/ใหม่
- คนหลายคน · ถือของบังตัว
- Hard negative: หมวกวางพื้น, แสงย้อน, ป้ายสะท้อน

### Checklist เก็บข้อมูล (W4 / post go-live v1)

| # | งาน | ผ่านเมื่อ |
|---|------|----------|
| 1 | เก็บรูป `no_helmet` ≥ 500 (train+valid) | นับใน `train/labels` + `valid/labels` |
| 2 | เก็บรูป `no_vest` ≥ 500 | เช่นกัน |
| 3 | Hard negative ≥ 200 | ไม่มี bbox หรือไม่ใช่ class เป้าหมาย |
| 4 | มีรูปแดด / ฝนหรือแสงโรงงาน / กลางคืน อย่างน้อยอย่างละชุด | บันทึกแหล่งที่มา |
| 5 | `data.yaml` ยังเป็น 5 class ตามตารางด้านบน | อย่า rename หลัง promote |

## ขั้นตอนถัดไป

1. ใส่รูป + label ใน `train/` และ `valid/`
2. อัปโหลด ZIP ใน **AI Studio → Datasets** (category: `safety_ppe`) หรือชี้ path นี้ใน `DATASETS_DIR`
3. เทรน: base `yolov8n.pt`, epochs 80–150, imgsz 640, GPU
4. Promote เป็น `IVAP TH PPE Core v1` / `safety_helmet` (หรือ v2 ถ้าเปลี่ยน class เป็น no_helmet/no_vest)
5. ติดตั้งน้ำหนัก: `python -m scripts.bootstrap_ppe_models --install-ppe-core path/to/best.pt`

เอกสารเต็ม: [แนวทางเทรนโมเดล-SaaS-PPE.md](../../docs/แนวทางเทรนโมเดล-SaaS-PPE.md) · สถานะงาน: [สถานะงานที่เหลือ.md](../../docs/สถานะงานที่เหลือ.md)
