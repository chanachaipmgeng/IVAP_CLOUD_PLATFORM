# ขั้นตอนตอบสนองคำขอใช้สิทธิของเจ้าของข้อมูล (Data Subject Request — DSR)

> **ร่างเทมเพลต — ให้ฝ่ายกฎหมายตรวจทาน SLA และแบบฟอร์มก่อนใช้จริง**
> บริบท: เจ้าของข้อมูล (พนักงานของลูกค้า) ยื่นคำขอต่อ **ลูกค้า (ผู้ควบคุมข้อมูล)**
> แล้วลูกค้าส่งต่อให้ทีม IVAP (ผู้ประมวลผล) ดำเนินการทางเทคนิค

## SLA

| ขั้น | เวลา |
|---|---|
| ตอบรับคำขอ (acknowledge) จากลูกค้า | 2 วันทำการ |
| ดำเนินการทางเทคนิคเสร็จ | 7 วันทำการ |
| กรอบเวลารวมของผู้ควบคุมตาม PDPA | 30 วัน นับแต่รับคำขอ |

ทุกคำขอต้องลงทะเบียนใน DSR log (ตารางท้ายเอกสาร) และการดำเนินการทุกครั้ง
ถูกบันทึกอัตโนมัติใน audit log ของระบบ (แก้ไข/ลบไม่ได้)

## สิทธิและวิธีดำเนินการทางเทคนิค

### 1. สิทธิขอเข้าถึงข้อมูล (Right of Access)
- **บัญชีผู้ใช้**: export ข้อมูลจากหน้า Users / API `GET /users/{id}`
- **เหตุการณ์ที่เกี่ยวข้อง**: ค้นจากหน้า Events (กรองด้วยชื่อ/ช่วงเวลา) + data export
- **สถานะ face enrollment**: ตรวจจากหน้า Users → Face (มี/ไม่มี embedding)
- ส่งมอบผ่านลูกค้าเป็นไฟล์ export — ห้ามส่งตรงถึงเจ้าของข้อมูลเว้นแต่ลูกค้าสั่ง

### 2. สิทธิขอแก้ไขข้อมูล (Rectification)
- แก้ชื่อ/อีเมล/ข้อมูลโปรไฟล์: หน้า Users → Edit (`PUT /users/{id}`)

### 3. สิทธิขอลบข้อมูล (Erasure) — สำคัญที่สุดสำหรับระบบนี้

**API แนะนำ (Phase 2):** ดู [erasure-api.md](./erasure-api.md)

1. สร้างคำขอ: `POST /enterprise/erasure-requests` (`scope=user`, `subject_user_id`)
2. อนุมัติ: `POST /enterprise/erasure-requests/{id}/approve`
3. ดำเนินการ: `POST /enterprise/erasure-requests/{id}/execute`
   — ลบ face embedding, deactivate + revoke session, anonymize email/name,
   บันทึก evidence + audit `pdpa.erasure_executed`
4. (ทางเลือกมือ) Face → Remove / deactivate ทีละขั้นยังใช้ได้เหมือนเดิม
5. **Snapshot/clip**: ไม่ลบอัตโนมัติจาก user erasure — ใช้ retention หรือกรอง events;
   ลบทั้ง tenant: `scope=company` execute หรือ `scripts/offboard_tenant_media.py`
   (**media-only** — แถว DB/audit คงไว้; ดู นโยบายเก็บรักษาข้อมูล.md)
6. แจ้งข้อจำกัด backup (14–30 วัน) + audit log ไม่ลบ
7. แนบ `erasure_requests.evidence` / audit ref ใน DSR log

### 4. สิทธิถอน consent (Face Recognition)
- เท่ากับข้อ 3 ขั้นที่ 1 (ลบ embedding) — ต้องทำ **ทันทีที่ได้รับแจ้ง** ไม่รอ SLA ปกติ
- การถอน consent ไม่กระทบการตรวจจับ PPE ทั่วไป (ไม่ระบุตัวตน)

### 5. สิทธิคัดค้าน / ขอระงับ (Objection / Restriction)
- ปรึกษาฝ่ายกฎหมายเป็นรายกรณี — ทางเทคนิคทำได้โดย deactivate user
  และ/หรือจำกัดโซนกล้อง (ROI) ไม่ให้ครอบคลุมพื้นที่ทำงานของบุคคลนั้น

### 6. สิทธิขอโอนย้ายข้อมูล (Portability)
- `POST /enterprise/export-jobs` ด้วย `export_type=pdpa_full` (ZIP: company/users/cameras/events)
- กรองรายคนด้วย `filter.subject_user_id` — ส่งมอบผ่านลูกค้าเท่านั้น

## DSR Log (ทะเบียนคำขอ)

เก็บเป็นไฟล์/ระบบภายในของทีม support:

| วันที่รับ | ลูกค้า | ประเภทสิทธิ | ผู้ดำเนินการ | วันที่เสร็จ | หมายเหตุ/หลักฐาน (audit log ref) |
|---|---|---|---|---|---|
| | | | | | |
