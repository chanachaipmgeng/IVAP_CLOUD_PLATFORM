# เริ่มใหม่หมดเลย — ลบของเก่าแล้วรัน Docker ใหม่ (ใช้ pgvector / vector-512)

ใช้เมื่อต้องการ **ลบ stack เดิมทั้งหมด** แล้วติดตั้งใหม่ โดยใช้ **DB ภายใน Docker** (image `pgvector/pgvector:pg16`) เพื่อใช้ **vector-512** (pgvector) — **ไม่ใช้** DB ชื่อ ivap_dev ที่มีอยู่บน server นั้น

---

## สรุปสั้นๆ

| สิ่งที่ทำ | คำอธิบาย |
|-----------|----------|
| ลบ containers + volumes + networks ของ IVAP | `docker compose ... down -v` |
| (ถ้าต้องการ) ลบ images ด้วย | ให้ build ใหม่ทั้งหมด |
| ตั้ง .env ให้ใช้ DB ใน Docker | DB_HOST ไม่ตั้ง = ใช้ container `db` |
| รัน Docker ใหม่ | ได้ PostgreSQL แบบ pgvector ใน Docker + mockup จาก backup_data.sql |

**DB บน server (ivap_dev ที่มีอยู่แล้ว)** จะไม่ถูกแตะ — ระบบจะใช้ DB **ตัวใหม่ใน Docker** ชื่อเดียวกันได้ (เช่น `DB_NAME=ivap_dev`) ถ้าต้องการ

---

## ขั้นที่ 1: ไปที่ root โปรเจกต์

```bash
# Windows (PowerShell)
cd D:\Project\myProject\IVAP_PROJECT

# Linux
cd /opt/ivap
```

---

## ขั้นที่ 2: หยุดและลบของเก่าทั้งหมด

ใช้ไฟล์ env เดิมที่เคยใช้ (เช่น `.env.local` หรือ `.env.prod`):

```bash
# หยุดและลบ containers + networks + volumes (รวมข้อมูล DB ใน Docker)
docker compose -f docker-compose.prod.yml --env-file .env.local down -v
```

ถ้าต้องการ **ลบ images** ด้วย (ให้ build ใหม่ทั้งหมด):

```bash
docker rmi ivap_api:latest ivap_web:latest ivap_ai:latest 2>/dev/null || true
docker image prune -f
```

---

## ขั้นที่ 3: ตั้งค่า .env ใช้ DB ใน Docker (พร้อม vector)

สร้างหรือแก้ไฟล์ `.env.local` (หรือ `.env.prod` บน server) ให้มีค่าประมาณนี้:

```env
# ใช้ DB ภายใน Docker (ไม่ชี้ไปที่ DB บน server)
# ไม่ต้องตั้ง DB_HOST = ใช้ค่าเริ่มต้น "db" (container ใน stack)

DB_USER=ivap_user
DB_PASSWORD=รหัสผ่านที่ต้องการ
DB_NAME=ivap_dev

SECRET_KEY=คีย์ยาวๆ สำหรับ JWT
CORS_ORIGINS=http://localhost,http://127.0.0.1,http://YOUR_SERVER_IP
```

- **DB_NAME=ivap_dev** — ชื่อ DB **ใน Docker** จะเป็น ivap_dev (ไม่เกี่ยวกับ ivap_dev บน server)
- **DB_HOST** ไม่ต้องตั้ง — compose ใช้ `db` (container) เป็นค่าเริ่มต้น จึงใช้ PostgreSQL ใน Docker ที่มี **pgvector** (vector-512)

---

## ขั้นที่ 4: (Linux) แก้ line endings และให้สิทธิ์สคริปต์ init

ถ้าไฟล์ `.sh` มาจาก Windows (CRLF) จะเกิดข้อผิดพลาด `cannot execute: required file not found` — รันคำสั่งนี้ก่อนขึ้น stack:

```bash
# ลบ \r (CRLF) ให้เหลือ LF อย่างเดียว
sed -i 's/\r$//' scripts/db-init/*.sh
chmod +x scripts/db-init/*.sh
```

---

## ขั้นที่ 5: รัน Docker ใหม่

```bash
docker compose -f docker-compose.prod.yml --env-file .env.local up -d --build
```

- ครั้งแรก: จะสร้าง **volume ใหม่** → PostgreSQL ใน Docker จะรัน init → สร้าง **ivap_user** และ **restore จาก backup_data.sql** (mockup)
- ใช้ image **pgvector/pgvector:pg16** → มี extension **vector** (vector-512) ให้แล้ว

รอให้ทุก service ขึ้น (โดยเฉพาะ `api` ต้อง healthy) แล้วเปิด **http://localhost** หรือ **http://YOUR_SERVER_IP**

---

## สรุปความต่าง

| รายการ | DB บน server (เดิม) | DB ใน Docker (แบบนี้) |
|--------|----------------------|------------------------|
| ที่อยู่ | PostgreSQL บน host | Container ivap_db (pgvector image) |
| ชื่อ DB | ivap_dev (มีอยู่แล้ว) | ivap_dev (สร้างใหม่ใน container) |
| pgvector / vector-512 | ต้องติดตั้งบน server เอง | มีใน image แล้ว |
| ข้อมูล | ตามที่อยู่บน server | ใหม่จาก backup_data.sql (ครั้งแรก) |

ถ้าต้องการกลับไปใช้ DB บน server แทน Docker ให้ตั้ง **DB_HOST=IP หรือ hostname ของ server** และติดตั้ง pgvector บน PostgreSQL นั้น แล้วรัน migration เอง — ดูใน DOCKER_DEPLOYMENT_GUIDE.md
