# ขั้นตอน Deploy IVAP บน Linux Server ตั้งแต่ต้น

เอกสารนี้อธิบายขั้นตอน deploy ระบบ IVAP บน Linux server ตั้งแต่ติดตั้ง Docker จนถึงเปิดใช้งานได้

---

## สรุปภาพรวม

| ลำดับ | ขั้นตอน |
|-------|---------|
| 1 | เตรียม Linux Server (Ubuntu/Debian) |
| 2 | ติดตั้ง Docker และ Docker Compose |
| 3 | นำโปรเจกต์ขึ้น server (clone หรืออัปโหลด) |
| 4 | สร้างไฟล์ `.env.prod` ตั้งค่ารหัสผ่านและโดเมน |
| 5 | Build และรันด้วย `docker compose` |
| 6 | ตรวจสอบและทดสอบเข้าใช้งาน |

---

## ขั้นที่ 1: เตรียม Linux Server

### ข้อกำหนดเครื่อง

- **OS:** Ubuntu 22.04 LTS หรือ Debian 12 (แนะนำ)
- **RAM:** อย่างน้อย 4GB (ถ้าใช้ AI/ML เพิ่มตาม workload)
- **Disk:** อย่างน้อย 20GB
- **พอร์ตที่ต้องว่าง:** 80 (เว็บ), 5433 (PostgreSQL), 6379 (Redis), 5000 (AI), 8000 (API) — ถ้าใช้แค่เข้าเว็บผ่านพอร์ต 80 ก็เพียงพอ

### เข้าใช้งาน server

```bash
# SSH เข้า server (แทน YOUR_USER และ SERVER_IP ด้วยค่าจริง)
ssh YOUR_USER@SERVER_IP
```

---

## ขั้นที่ 2: ติดตั้ง Docker และ Docker Compose

รันคำสั่งต่อไปนี้บน server (Ubuntu/Debian):

```bash
# อัปเดตแพ็กเกจ
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg

# เพิ่ม GPG key และ repository ของ Docker
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# สำหรับ Ubuntu
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# สำหรับ Debian ใช้คำสั่งนี้แทนบรรทัดด้านบน:
# echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# ติดตั้ง Docker Engine และ Docker Compose plugin
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

ตรวจสอบว่าติดตั้งสำเร็จ:

```bash
docker --version
docker compose version
```

(ถ้าต้องการรัน Docker โดยไม่ต้องใช้ `sudo` ให้เพิ่ม user เข้า group docker: `sudo usermod -aG docker $USER` แล้ว logout/login ใหม่)

---

## ขั้นที่ 3: นำโปรเจกต์ขึ้น Server

เลือกวิธีใดวิธีหนึ่ง:

### วิธี A: โคลนจาก Git

```bash
sudo mkdir -p /opt/ivap
sudo git clone <URL_REPO_IVAP> /opt/ivap
cd /opt/ivap
sudo chown -R $USER:$USER .
```

แทน `<URL_REPO_IVAP>` ด้วย URL ของ repository จริง (เช่น `https://github.com/your-org/IVAP_PROJECT.git`)

### วิธี B: อัปโหลดโฟลเดอร์โปรเจกต์

- บีบอัดโฟลเดอร์โปรเจกต์ (รวม `IVAP_SERVICE`, `IVAP_WEB`, `IVAP_AI_SERVICE`, `docker-compose.prod.yml`) จากเครื่องคุณ
- อัปโหลดขึ้น server (scp, rsync, SFTP ฯลฯ) ไปไว้ที่ เช่น `/opt/ivap`
- แกะไฟล์แล้ว `cd /opt/ivap`

```bash
# ตัวอย่างถ้าใช้ scp จากเครื่องคุณ (รันบนเครื่องคุณ ไม่ใช่ server)
scp -r D:\Project\myProject\IVAP_PROJECT user@SERVER_IP:/opt/ivap
```

จากนั้นบน server:

```bash
cd /opt/ivap
```

---

## ขั้นที่ 4: สร้างไฟล์ Environment (.env.prod)

ที่ root โปรเจกต์ (โฟลเดอร์ที่มี `docker-compose.prod.yml`):

```bash
cd /opt/ivap

# สร้างไฟล์ .env.prod จากตัวอย่าง (เลือกอย่างใดอย่างหนึ่ง)
cp .env.prod.example .env.prod
# หรือใช้ค่าจาก API: cp IVAP_SERVICE/env.production .env.prod

nano .env.prod
```

ตั้งค่าตัวแปรที่ **จำเป็น** ให้ตรงกับ server ของคุณ (อย่างน้อยต้องมี):

```env
# Database (ใช้ DB ใน Docker stack — ครั้งแรกจะสร้าง DB ใหม่พร้อม mockup จาก backup_data.sql)
DB_USER=ivap_user
DB_PASSWORD=ตั้งรหัสผ่านที่แข็งแรง
DB_NAME=ivap_prod

# JWT / ความปลอดภัย (ต้องตั้ง)
SECRET_KEY=ตั้งคีย์ยาวๆ สุ่ม 32 ตัวอักษรขึ้นไป

# โดเมนที่อนุญาตให้เข้าเว็บ (ใส่ IP หรือ domain จริง)
CORS_ORIGINS=http://YOUR_SERVER_IP,https://yourdomain.com,http://localhost
```

- แทน `YOUR_SERVER_IP` ด้วย IP ของ server (เช่น `192.168.1.100` หรือ IP public)
- แทน `yourdomain.com` ด้วยโดเมนจริงถ้ามี
- **`DB_PASSWORD` และ `SECRET_KEY` ต้องตั้งค่า ไม่เว้นว่าง** — ถ้าไม่ตั้ง จะขึ้น error ตอนรัน `docker compose`

บันทึกไฟล์ (ใน nano: `Ctrl+O` แล้ว Enter, ออก: `Ctrl+X`)

> **ถ้าเจอ error "DB_PASSWORD variable is not set" หรือ "required variable DB_PASSWORD is missing"**  
> แสดงว่ายังไม่ได้ส่ง env file ตอนรัน compose ให้รันแบบมี `--env-file .env.prod` เสมอ เช่น  
> `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`

---

## ขั้นที่ 5: Build และรัน Docker Compose (Production)

ยังอยู่ที่ `/opt/ivap`:

```bash
# แก้ line endings (ถ้าไฟล์มาจาก Windows) และให้สิทธิ์รันสคริปต์ init
sed -i 's/\r$//' scripts/db-init/*.sh
chmod +x scripts/db-init/*.sh

# Build images และรันทุก service (DB, Redis, AI, API, Worker, Beat, Web)
# ครั้งแรก: DB จะถูกสร้างใหม่พร้อม mockup data จาก backup_data.sql
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

- ครั้งแรกจะใช้เวลา 5–15 นาที (โดยเฉพาะ build Angular และ Python)
- ถ้ามีข้อความถามหรือ error อ่านให้ครบแล้วแก้ตาม (เช่น พอร์ตถูกใช้แล้ว ต้องปิด service นั้นหรือเปลี่ยนพอร์ตใน compose)

---

## ขั้นที่ 6: ตรวจสอบและทดสอบ

### ดูสถานะ container

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
```

ควรเห็นทุก service อยู่ในสถานะ **Up** (หรือ Up (healthy)):  
`ivap_db`, `ivap_redis`, `ivap_ai`, `ivap_api`, `ivap_worker`, `ivap_beat`, `ivap_web`

### ดู log ถ้ามีปัญหา

```bash
# log API (รวม migration)
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f api

# log Web
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f web
```

กด `Ctrl+C` เพื่อหยุดดู log

### ทดสอบเข้าใช้งาน

- เปิดเบราว์เซอร์: **http://YOUR_SERVER_IP** (หรือ **https://yourdomain.com** ถ้าตั้ง Nginx/SSL ไว้ด้านหน้า)
- ควรเห็นหน้า IVAP และเรียก API ผ่าน path `/api/` ได้ (Nginx จะ proxy ไปที่ backend ให้)

---

## รัน Restore backup บน Server

เมื่อต้องการ restore ข้อมูลจาก `backup_data.sql` เข้า DB ใน Docker (เช่น หลังลบ volume หรือต้องการ reset ข้อมูล):

```bash
cd /opt/ivap   # หรือ path ที่ deploy ไว้

# ให้แน่ใจว่า stack รันอยู่ (มี container ivap_db)
docker compose -f docker-compose.prod.yml --env-file .env.prod ps

# แก้ line endings ของสคริปต์ถ้าโคลนจาก Windows (รันครั้งเดียว)
sed -i 's/\r$//' scripts/restore-db-from-backup.sh
chmod +x scripts/restore-db-from-backup.sh

# รัน restore (อ่าน DB_USER, DB_NAME, DB_PASSWORD จาก .env.prod)
./scripts/restore-db-from-backup.sh
# หรือระบุ path ไฟล์ backup: ./scripts/restore-db-from-backup.sh /opt/ivap/backup_data.sql
```

หลัง restore เสร็จ รีสตาร์ท api แล้ว (ถ้าต้องการ) รีเซ็ตรหัส admin ถ้า login ไม่ได้:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod restart api

# ถ้า login ไม่ได้ (401): รีเซ็ตรหัส admin เป็น Admin@123
docker compose -f docker-compose.prod.yml --env-file .env.prod exec api \
  python -m scripts.reset_admin_password_after_restore --username admin --password Admin@123
```

---

## คำสั่งที่ใช้บ่อยหลัง Deploy

```bash
# ดูสถานะ
docker compose -f docker-compose.prod.yml --env-file .env.prod ps

# ดู log แบบ realtime
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f

# หยุดทุก service
docker compose -f docker-compose.prod.yml --env-file .env.prod down

# เริ่มใหม่ (ไม่ลบข้อมูล DB)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d

# อัปเดตโค้ดแล้ว build ใหม่
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

---

## หมายเหตุสำคัญ

1. **ห้ามใช้ `.env.local` บน server จริง** — ใช้เฉพาะ `.env.prod` และอย่า commit ไฟล์ที่มีรหัสผ่านขึ้น Git
2. **รหัสผ่านใน `.env.prod`** — ถ้า `DB_PASSWORD` มีตัวอักษรพิเศษเช่น `@` ใน connection string อาจต้องใช้รูปแบบ URL-encoded (เช่น `%40` แทน `@`) ตามที่เอกสาร DOCKER_DEPLOYMENT_GUIDE.md อธิบาย
3. **Frontend API URL** — ถ้า build ใช้ relative URL (`/api/v1`) อยู่แล้ว จะเข้าเว็บผ่าน IP หรือ domain ใดก็ได้โดย Nginx proxy ไปที่ API ให้
4. **การ restore ข้อมูล DB** — บน Linux ใช้ `scripts/restore-db-from-backup.sh` (ดูหัวข้อ "รัน Restore backup บน Server" ด้านบน); บน Windows ใช้ `scripts/restore-db-from-backup.ps1 -Docker`; รายละเอียดเพิ่มใน `docs/DOCKER_DEPLOYMENT_GUIDE.md`
5. **โมเดล `.pt` บน production** — image ของ `api` ไม่รวม `models/` (`.dockerignore`); ต้องมีไฟล์บน host ที่ `./IVAP_SERVICE/models` และ compose prod จะ mount เข้า `/app/models` — ดู **`docs/PRODUCTION_RUNBOOK.md`**
6. **HTTP 429** — ใน production มี rate limit ต่อ IP; path `/api/v1/ai-models/` ยกเว้นจาก limit เริ่มต้น และปรับค่าได้ที่ `RATE_LIMIT_*` ใน `.env.prod` — ดู **`docs/PRODUCTION_RUNBOOK.md`**

รายละเอียดปฏิบัติการสั้นๆ (compose, 429, โมเดล, DB): **`docs/PRODUCTION_RUNBOOK.md`**

รายละเอียดเพิ่มเติม (รวมถึงการใช้ DB ภายนอก ปัญหาและแนวทางแก้) ดูใน **`docs/DOCKER_DEPLOYMENT_GUIDE.md`**
