# คู่มือการรัน Database Migration

**Migration Revision:** `70d6deefd3a5`  
**Revises:** `fc09d46585d6`

---

## วิธีรัน Migration

### Windows (PowerShell)

```powershell
# 1. ไปที่ directory IVAP_SERVICE
cd D:\Project\myProject\IVAP_PROJECT\IVAP_SERVICE

# 2. ตรวจสอบสถานะปัจจุบัน
python -m alembic current

# 3. ตรวจสอบ migration ที่จะรัน
python -m alembic history

# 4. รัน migration
python -m alembic upgrade head

# 5. ตรวจสอบผลลัพธ์
python -m alembic current
```

### Linux/Mac

```bash
# 1. ไปที่ directory IVAP_SERVICE
cd IVAP_SERVICE

# 2. ตรวจสอบสถานะปัจจุบัน
alembic current

# 3. ตรวจสอบ migration ที่จะรัน
alembic history

# 4. รัน migration
alembic upgrade head

# 5. ตรวจสอบผลลัพธ์
alembic current
```

---

## สิ่งที่ Migration จะทำ

### 1. สร้าง Enum Types (7 types)
- `organizationtype`
- `sitetype`
- `iotdevicetype`
- `iotprotocol`
- `fleetvehicletype`
- `aimodelframework`
- `incidentstatus`

### 2. อัปเดต Tables เดิม
- `company` - เพิ่ม 3 columns
- `member` - เพิ่ม 1 column
- `cameras` - เพิ่ม 2 columns + FK
- `safety_rules` - เพิ่ม FK

### 3. สร้าง Tables ใหม่ (8 tables)
- `sites`
- `iot_sensors`
- `fleet_vehicles`
- `ai_model_registry`
- `analytics_configs`
- `safety_incidents`
- `traffic_metrics`
- `incident_audit_logs`

---

## การตรวจสอบหลัง Migration

### ตรวจสอบใน PostgreSQL

```sql
-- ตรวจสอบ tables ใหม่
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name IN (
    'sites', 'iot_sensors', 'fleet_vehicles', 
    'ai_model_registry', 'analytics_configs', 
    'safety_incidents', 'traffic_metrics', 
    'incident_audit_logs'
)
ORDER BY table_name;

-- ตรวจสอบ columns ใหม่ใน company
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'company' 
AND column_name IN ('org_type', 'subscription_plan', 'config_settings');

-- ตรวจสอบ foreign keys
SELECT
    tc.table_name, 
    kcu.column_name, 
    ccu.table_name AS foreign_table_name
FROM information_schema.table_constraints AS tc 
JOIN information_schema.key_column_usage AS kcu
    ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
    ON ccu.constraint_name = tc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
AND tc.table_name IN ('sites', 'iot_sensors', 'fleet_vehicles', 'analytics_configs', 'safety_incidents')
ORDER BY tc.table_name;
```

---

## Rollback (ถ้าจำเป็น)

```bash
# Downgrade 1 revision
python -m alembic downgrade -1

# หรือ downgrade ไปยัง revision เฉพาะ
python -m alembic downgrade fc09d46585d6
```

**คำเตือน:** Rollback จะลบ tables และ columns ใหม่ทั้งหมด

---

## Troubleshooting

### ปัญหา: Module not found
**แก้ไข:** ตรวจสอบว่า virtual environment ถูก activate และ dependencies ติดตั้งครบ

### ปัญหา: Database connection error
**แก้ไข:** ตรวจสอบ `DATABASE_URL` ใน `.env` file

### ปัญหา: Permission denied
**แก้ไข:** ตรวจสอบว่า database user มีสิทธิ์ CREATE TABLE, ALTER TABLE

---

## สรุป

✅ **Migration Script พร้อมใช้งาน**

- **ไฟล์:** `migrations/versions/phase1_phase2_add_new_models.py`
- **Revision ID:** `70d6deefd3a5`
- **Revises:** `fc09d46585d6`

**รัน migration:**
```bash
cd IVAP_SERVICE
python -m alembic upgrade head
```


