# เอกสารเตรียมการสำหรับการตรวจทานทางกฎหมาย (Legal Review Preparation Pack)

> **สิ่งที่เอกสารนี้เป็น:** บันทึกนำ (cover memo) ที่ทีมวิศวกรรมจัดทำเพื่อ **ส่งมอบให้ที่
> ปรึกษากฎหมาย (PDPA counsel) ตรวจทาน** ชุดเอกสาร PDPA ของ IVAP
> **สิ่งที่เอกสารนี้ไม่ใช่:** การตรวจทานทางกฎหมาย หรือความเห็นทางกฎหมาย — ทีมวิศวกรรม
> ไม่ใช่ที่ปรึกษากฎหมาย ทุกข้อที่ต้องวินิจฉัยทางกฎหมายถูกแยกไว้ในหมวด 3–4 เพื่อให้ counsel
> เป็นผู้ชี้ขาด
>
> **จุดประสงค์:** ให้ counsel (1) เชื่อถือข้อกล่าวอ้างทางเทคนิคในเอกสารได้เพราะมีหลักฐาน
> ในโค้ดกำกับ (หมวด 2) และ (2) โฟกัสเวลากับสิ่งที่ต้องตัดสินจริง ๆ (หมวด 3–4)

อัปเดตล่าสุด: 2026-08-27

> **Go-live W3/W4:** ส่งชุดนี้ให้ counsel พร้อม [สัญญา-SaaS-PPE-ข้อจำกัด-AI.md](../สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) — ติ๊กสถานะใน [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md) แถว `pdpa` / `doc-3` เมื่อได้ sign-off

---

## 1. รายการเอกสารในชุด PDPA

| ไฟล์ | เนื้อหา | สถานะ |
|---|---|---|
| [README.md](README.md) | ภาพรวม + บทบาท controller/processor + เช็คลิสต์รับลูกค้า | ร่าง — รอ counsel |
| [DPA-template.md](DPA-template.md) | ร่างข้อตกลงประมวลผลข้อมูล (แนบท้ายสัญญา) | ร่าง — รอ counsel |
| [นโยบายเก็บรักษาข้อมูล.md](นโยบายเก็บรักษาข้อมูล.md) | ประเภทข้อมูล / ระยะเก็บ / วิธีทำลาย | ร่าง — ระยะเก็บรอ counsel+ธุรกิจ |
| [ขั้นตอน-DSR.md](ขั้นตอน-DSR.md) | ขั้นตอนตอบคำขอเจ้าของข้อมูล + SLA | ร่าง — SLA รอ counsel |

---

## 2. แผนที่ข้อกล่าวอ้าง → หลักฐานในโค้ด (Claim → Evidence)

counsel ใช้ตารางนี้ตรวจว่า “สิ่งที่เอกสารบอกว่าระบบทำ” มีอยู่จริง มาตรการใน **DPA ภาคผนวก ก**
และกลไกใน **นโยบายเก็บรักษา/DSR** อ้างอิงถึงจุดต่อไปนี้ (ทุกข้อมีชุดทดสอบอัตโนมัติใน CI):

| ข้อกล่าวอ้างในเอกสาร | หลักฐาน (ไฟล์/กลไก) | ทดสอบ |
|---|---|---|
| แยกข้อมูลผู้เช่าด้วย `company_id` | ทุก model มี `company_id` (FK CASCADE) | `tests/test_cross_tenant_isolation.py` |
| RLS ระดับฐานข้อมูล (FORCE, non-superuser) | migration `042_tenant_rls`, `deploy/postgres-init/` | cross-tenant suite |
| audit log แก้ไข/ลบไม่ได้ (append-only) | trigger ใน migration `038_audit_logs_immutable` | `tests/test_audit_logging.py` |
| รหัสผ่าน hash bcrypt + นโยบาย NIST | `app/core/security.py`, `app/core/password_policy.py` | `tests/test_auth_mfa.py` |
| JWT เพิกถอนได้ + refresh ใช้ครั้งเดียว | `token_revocation_service.py`, `security.py` | `tests/test_auth_token_security.py` |
| ล็อกบัญชีเมื่อ login ผิดซ้ำ | `user_service._record_failed_login` | `tests/test_auth.py` |
| MFA (TOTP) + บังคับตามบทบาท | `mfa_policy_service.py`, migration `041`/`043` | `tests/test_mfa_enforcement.py` |
| หมุนกุญแจ JWT ไม่ต้อง logout | `app/core/jwt_keys.py` (`kid` keyring) | `tests/test_jwt_key_rotation.py` |
| RBAC ราย resource/action | `require_permission(...)`, `ENABLE_RBAC_AUTH` | `tests/test_enterprise_rbac_auth.py` |
| เข้ารหัส credential กล้องขณะพัก | `app/utils/credential_crypto.py` (Fernet) | — |
| ลบ face embedding รายคน (opt-out/erasure) | `DELETE /users/{id}/face` (`users.py`) → audit | `tests/` users |
| DSR erasure workflow (request→approve→execute) | `POST /enterprise/erasure-requests*` + audit `pdpa.erasure_*` | `tests/test_usage_metering_pdpa.py` |
| PDPA portability ZIP | `export_type=pdpa_full` → ZIP (company/users/cameras/events) | same |
| Usage metering / soft·hard quotas | `usage_daily_rollups` + `companies.usage_quotas`; hard blocks pipeline start | same |
| ลบ user = เพิกถอนทุก session ทันที | `user_service` + `revoke_all_for_user` | `tests/test_auth_token_security.py` |
| งานลบข้อมูลตาม retention ต่อ tenant | `app/services/retention_policy.py` (leader-gated) | `tests/test_retention_policy.py` |
| ตั้ง retention ต่อ tenant ผ่าน UI | `PUT /settings/retention` → `company_settings.retention_policy` | `tests/test_settings_retention.py` + E2E |
| ลบไฟล์สื่อทั้ง tenant ตอน offboarding | `scripts/offboard_tenant_media.py`, `tenant_offboarding_service.py` → audit | `tests/test_tenant_offboarding.py` |
| สำรอง + ซ้อมกู้คืน | `scripts/backup.sh` / `restore.sh` | runbook `docs/postgres-ha-และ-backup.md` |
| สแกนช่องโหว่ใน CI | pip-audit, npm audit, Trivy, gitleaks | `.github/workflows/ci.yml` |

> หากข้อใดในตารางนี้ counsel ต้องการเห็นการพิสูจน์สด ทีมวิศวกรรมสาธิตบน stack ได้ทันที
> (หลายรายการทำ live-verify ไปแล้ว — ดู commit log และ `docs/ความปลอดภัยและการปฏิบัติการ.md`)

---

## 3. สิ่งที่ต้องให้กฎหมาย/ธุรกิจกรอกหรือตัดสิน (ก่อนใช้จริง)

รายการที่ยัง **เว้นว่างโดยเจตนา** หรือเป็นดุลพินิจ — วิศวกรรมกรอกแทนไม่ได้:

| # | รายการ | อยู่ที่ | ผู้ตัดสิน |
|---|---|---|---|
| 3.1 | ชื่อนิติบุคคลผู้ให้บริการ (processor) | DPA §ต้นเอกสาร | ธุรกิจ |
| 3.2 | เพดานความรับผิด/การชดใช้ | DPA ข้อ 5 | กฎหมาย |
| 3.3 | รายชื่อ sub-processor + ที่ตั้งข้อมูล | DPA ภาคผนวก ข | ธุรกิจ+กฎหมาย |
| 3.4 | ระยะเก็บจริงแต่ละประเภทข้อมูล | นโยบายเก็บรักษา ตารางหลัก | ธุรกิจ+กฎหมาย ต่อสัญญา |
| 3.5 | ระยะเก็บ **audit log** (1–2 ปี?) | นโยบายเก็บรักษา + open Q 4.1 | กฎหมาย |
| 3.6 | SLA ของ DSR (2/7/30 วัน — เหมาะสมหรือไม่) | ขั้นตอน-DSR §SLA | กฎหมาย |
| 3.7 | ถ้อยคำแจ้งเหตุละเมิด 72 ชม. | DPA ข้อ 2(4) | กฎหมาย |
| 3.8 | encryption-at-rest ตาม hosting จริง | DPA ภาคผนวก ก | วิศวกรรม+กฎหมายยืนยัน |
| 3.9 | การโอนข้อมูลออกนอกราชอาณาจักร (ถ้ามี cloud ตปท.) | DPA ข้อ 2(8), ภาคผนวก ข | กฎหมาย |

---

## 4. คำถามเปิดสำหรับ counsel (ประเด็นที่ต้องวินิจฉัย)

1. **สิทธิถูกลบ vs. หน้าที่เก็บ audit log** — ระบบออกแบบ `audit_logs` เป็น append-only
   (แก้/ลบไม่ได้ที่ระดับ DB) และ FK เป็น RESTRICT จึงลบแถว `companies` ตรง ๆ ไม่ได้ถ้ายังมี
   audit อ้างอิง ผลคือ **เมื่อลูกค้า offboard เราลบไฟล์สื่อ+ข้อมูลได้ แต่ audit trail ของ
   tenant ยังอยู่** — counsel ต้องกำหนด: เก็บได้นานเท่าใดภายใต้ฐานอะไร และเมื่อครบให้ลบทั้งชุด
   หรือ anonymize (ต้องสร้างกลไก anonymize เพิ่ม — ดู checklist ในนโยบายเก็บรักษา)
2. **ฐานทางกฎหมายของ CCTV** — เอกสารสมมุติว่าลูกค้า (controller) ใช้ “ประโยชน์โดยชอบธรรม”
   + ป้ายแจ้งเตือน ถูกต้องหรือควรระบุเป็นเงื่อนไขในสัญญา/README ให้ชัดกว่านี้?
3. **Consent ของ face recognition** — เอกสารกำหนดให้ controller เก็บ explicit consent เอง
   และระบบมี opt-out (ลบ embedding) เพียงพอต่อมาตรา 26 หรือไม่ ต้องมีแบบฟอร์ม consent แนบ?
4. **บทบาท controller/processor** — การจัดเราเป็น processor (ประมวลผลตามคำสั่ง controller)
   ถูกต้องในทุกกิจกรรมหรือไม่ (โดยเฉพาะ audit log ของ **ผู้ใช้ระบบ** ซึ่งเรากำหนดเองบางส่วน)
5. **DSR ผ่าน controller เท่านั้น** — เอกสารห้ามเราตอบเจ้าของข้อมูลโดยตรง (ส่งผ่านลูกค้า)
   สอดคล้องกับหน้าที่ processor หรือไม่
6. **RoPA** — เราต้องจัดทำบันทึกรายการประมวลผลส่วนของ processor แค่ไหน มีเทมเพลตแนะนำหรือไม่

---

## 5. เช็คลิสต์ก่อนนำไปใช้กับลูกค้าจริง (procedural)

- [ ] counsel ตรวจทาน DPA + 3 นโยบาย และแก้ถ้อยคำข้อ 3–4 ข้างต้น
- [ ] กรอกช่องว่างทั้งหมดในหมวด 3
- [ ] วิศวกรรมยืนยัน encryption-at-rest ตาม hosting จริง (ข้อ 3.8)
- [ ] จัดทำแบบฟอร์ม consent face recognition (ถ้า counsel เห็นว่าจำเป็น — ข้อ 4.3)
- [ ] ตัดสินนโยบาย audit retention + สร้างกลไก anonymize ถ้าจำเป็น (ข้อ 4.1)
- [ ] แปลง “ร่าง” เป็น “ฉบับใช้งาน” — ลบ watermark เตือนออกจากหัวเอกสาร
- [ ] ทดสอบ flow ลบข้อมูลจริง 1 รอบต่อลูกค้าใหม่ (face embedding + user + offboard media)

---

## 6. บันทึกการเปลี่ยนแปลง

- **2026-07-22** — สร้างเอกสารนี้; ปรับ 4 เอกสารให้ตรงระบบจริง (retention job รวมเป็น
  `retention_policy.py`, เพิ่มสคริปต์ offboarding, แก้ path endpoint DSR
  `/face-embedding`→`/face`, เพิ่ม MFA/RLS/JWT-rotation ใน DPA ภาคผนวก ก, ระบุข้อจำกัด
  append-only audit เมื่อ offboard)
