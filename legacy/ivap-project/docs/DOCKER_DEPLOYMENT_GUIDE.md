# คู่มือ Deploy IVAP บน Linux Server ด้วย Docker

เอกสารนี้อธิบายวิธี deploy ระบบ IVAP ทั้งหมด (Frontend, Backend API, Database, Redis, Celery Worker/Beat) บน Linux server โดยใช้ Docker ให้ครบทุกส่วน

**Runbook สั้น (compose, โมเดล, 429, DB):** ดู [PRODUCTION_RUNBOOK.md](./PRODUCTION_RUNBOOK.md)

---

## สารบัญ

1. [ทดสอบ deploy ที่เครื่องตัวเอง (Local)](#ทดสอบ-deploy-ที่เครื่องตัวเอง-local)
2. [ภาพรวมสถาปัตยกรรม](#ภาพรวมสถาปัตยกรรม)
3. [สิ่งที่ต้องเตรียมบน Server](#สิ่งที่ต้องเตรียมบน-server)
4. [ไฟล์และโฟลเดอร์ที่เกี่ยวข้อง](#ไฟล์และโฟลเดอร์ที่เกี่ยวข้อง)
5. [ขั้นตอนการ Deploy](#ขั้นตอนการ-deploy)
6. [การตั้งค่า Environment](#การตั้งค่า-environment)
7. [Frontend และ API URL](#frontend-และ-api-url)
8. [คำสั่งที่ใช้บ่อย](#คำสั่งที่ใช้บ่อย)
9. [การอัปเดตระบบ](#การอัปเดตระบบ)
10. [ปัญหาและแนวทางแก้](#ปัญหาและแนวทางแก้)

---

## ทดสอบ deploy ที่เครื่องตัวเอง (Local)

รันชุด Docker แบบ production บนเครื่องเรา (Windows/macOS/Linux) ก่อน deploy ขึ้น server จริง

### สิ่งที่ต้องมี

- ติดตั้ง **Docker Desktop** (Windows/Mac) หรือ Docker Engine + Docker Compose (Linux)  
- พอร์ต **80**, **6379**, **5433** ว่าง (DB ใน stack ใช้ 5433:5432)

### ขั้นตอนทดสอบ deploy ที่เครื่องตัวเอง

1. **เปิด terminal ที่ root โปรเจกต์**
   ```powershell
   cd D:\Project\myProject\IVAP_PROJECT
   ```

2. **เช็ค .env.local** — ตั้ง DB_USER, DB_PASSWORD, DB_NAME (ค่าเริ่มต้น DB_NAME=ivap_dev, DB_HOST=db):
   ```env
   DB_USER=ivap_user
   DB_PASSWORD=รหัสผ่านที่ต้องการ
   DB_NAME=ivap_dev
   SECRET_KEY=local-dev-secret-key-change-in-production
   CORS_ORIGINS=http://localhost,http://127.0.0.1
   ```

3. **(ถ้าต้องการเริ่มใหม่) ลบ stack เก่า**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local down
   ```

4. **รัน deploy ทดสอบ (รวม DB ใน stack)**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local up -d --build
   ```

5. **รอ build และ start ครบ** — ครั้งแรกอาจ 5–15 นาที (โดยเฉพาะ build Angular)

6. **ตรวจสอบ**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local ps
   ```
   เปิดเบราว์เซอร์ **http://localhost** — ควรเห็นหน้า IVAP และเรียก API ได้

7. **เมื่อทดสอบเสร็จ — หยุดและลบ container**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local down
   ```

### กรณีใช้ DB ภายนอก (ไม่ใช้ DB ใน stack)

ตั้ง `DB_HOST=host.docker.internal` (หรือชื่อ container/IP ของ DB) ใน `.env.local` แล้วรันคำสั่งเดียวกับด้านบน — api จะเชื่อมไปที่ DB ที่คุณกำหนด

### สร้าง Database Docker (รันเฉพาะ DB)

ถ้าต้องการสร้าง/รันเฉพาะ PostgreSQL + pgvector ใน Docker (แล้วค่อยรัน IVAP แยก):

1. **รัน DB**
   ```powershell
   cd D:\Project\myProject\IVAP_PROJECT
   docker compose -f docker-compose.database.yml --env-file .env.local up -d
   ```
   จะได้ container **ivap_db** พอร์ต 5432 (ถ้าพอร์ต 5432 ถูกใช้อยู่ แก้ในไฟล์เป็น `"5433:5432"`)

2. **ตั้ง .env.local ให้ IVAP ชี้ไปที่ DB นี้**
   ```env
   DB_HOST=host.docker.internal
   DB_USER=postgres
   DB_PASSWORD=localdev123
   DB_NAME=ivap_dev
   ```
   (ค่าให้ตรงกับที่ใช้ใน `docker-compose.database.yml` / `.env.local`)

3. **รัน IVAP**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local up -d --build
   ```

**หมายเหตุ:** `.env.local` ใช้สำหรับทดสอบบนเครื่องเท่านั้น ห้ามใช้บน server จริง — บน server ใช้ `.env.prod` และตั้ง `SECRET_KEY`, รหัส DB ให้แข็งแรง

### เมื่อรันด้วย Docker เท่านั้น (ทดสอบก่อนนำขึ้น server)

- **ไม่จำเป็นต้องมี .venv** บนเครื่อง — แอปรันใน container; ลบ `.venv` ใน IVAP_SERVICE ได้เพื่อประหยัดพื้นที่ (สร้างใหม่ได้เมื่อจะรัน API บนเครื่องอีกครั้ง)
- **API Slim:** ถ้าใช้ AI microservice เท่านั้น และไม่ใช้ process_video_frame / detect_pose ใน API สามารถใช้ image API แบบ slim เพื่อลดพื้นที่: `docker compose -f docker-compose.yml -f docker-compose.slim.yml up -d --build` (ดูรายละเอียดที่ `IVAP_SERVICE/docs/AI_MICROSERVICE_AND_DEPS.md`)

---

## ภาพรวมสถาปัตยกรรม

เมื่อ deploy ด้วย `docker-compose.prod.yml` จะมีบริการดังนี้ (**รวม DB ใน stack**):

| Service | Container | Port | คำอธิบาย |
|--------|-----------|------|----------|
| **db** | ivap_db | 5433 (host) | PostgreSQL + pgvector |
| **redis** | ivap_redis | 6379 | Redis (cache และ Celery broker) |
| **ai_engine** | ivap_ai | 5000 (host/ภายใน) | AI Microservice — Object detection, Face embedding, PPE |
| **api** | ivap_api | 8000 (ภายใน) | FastAPI Backend — รัน migration อัตโนมัติ เรียก ai_engine เมื่อตั้ง AI_SERVICE_URL |
| **worker** | ivap_worker | - | Celery Worker (งานพื้นหลัง) |
| **beat** | ivap_beat | - | Celery Beat (กำหนดเวลา task) |
| **web** | ivap_web | **80** | Angular Frontend + Nginx (จุดเข้าใช้งานหลัก) |

- ผู้ใช้เข้าใช้งานผ่าน **พอร์ต 80** (เว็บ)  
- Nginx ใน `web` จะส่ง `/api/` ไปที่ container `api` อัตโนมัติ  
- **DB_HOST** ค่าเริ่มต้นเป็น `db` (container ใน stack) — ไม่ต้องตั้งใน .env ก็ได้  
- **AI microservice:** `ai_engine` (พอร์ต 5000) — main API ตั้ง `AI_SERVICE_URL=http://ai_engine:5000` แล้วส่ง face/object detection ไปที่ microservice; รายละเอียดดูที่ `IVAP_AI_SERVICE/README.md`

### Deploy เอาไปได้เลย (รวม DB) — DB ใหม่พร้อม mockup จาก backup_data.sql

เมื่อใช้ `docker-compose.prod.yml` ปัจจุบัน:

- **ครั้งแรกที่รัน** (volume `postgres_data` ยังว่าง): PostgreSQL จะรัน init scripts อัตโนมัติ → สร้าง role **ivap_user** และ **restore ข้อมูลจาก `backup_data.sql`** (mockup data ทั้งหมด)
- ครั้งถัดไปที่รัน (volume มีข้อมูลอยู่แล้ว): จะไม่รัน init ซ้ำ — ข้อมูลเดิมยังอยู่

1. ตั้งค่าใน `.env.prod` (หรือ `.env`):
   - **DB_PASSWORD** = รหัสผ่าน DB (บังคับ) — ใช้กับทั้ง postgres และ ivap_user ในการ init
   - **DB_USER** = ใช้ **ivap_user** ถ้าต้องการให้ API เข้า DB ตาม backup (แนะนำ)
   - **DB_NAME** = ใช้ค่าเริ่มต้นได้ (ivap_prod)
   - **SECRET_KEY** = คีย์สำหรับ JWT
   - **CORS_ORIGINS** = โดเมนที่อนุญาต
   - **AI_SERVICE_URL** = ไม่ต้องตั้ง (prod compose ใช้ http://ai_engine:5000 เป็น default)
2. **บน Linux:** ให้สิทธิ์รันสคริปต์ init (ครั้งเดียว):  
   `chmod +x scripts/db-init/*.sh`
3. รัน: `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`

**ถ้าต้องการ "ล้าง DB แล้วสร้างใหม่พร้อม mockup อีกครั้ง":**

```bash
# หยุด stack แล้วลบ volume ข้อมูล DB
docker compose -f docker-compose.prod.yml --env-file .env.prod down -v

# เริ่มใหม่ — init จะรันอีกครั้ง (restore backup_data.sql)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d
```

**หมายเหตุ:** หลัง restore จาก backup ถ้า login ไม่ได้ (401) ให้รีเซ็ตรหัส admin ตามหัวข้อ "ปัญหาและแนวทางแก้" ด้านล่าง (หรือใช้สคริปต์ `reset_admin_password_after_restore`)

**ตัวอย่าง .env (ใช้ DB ใน stack + mockup จาก backup_data.sql):**

```env
DB_USER=ivap_user
DB_PASSWORD=your_password
DB_NAME=ivap_prod
SECRET_KEY=your-secret-key
CORS_ORIGINS=http://localhost,https://yourdomain.com
```

### ถ้าต้องการใช้ DB ภายนอก (ไม่ใช้ DB ใน stack)

ตั้ง **DB_HOST** ใน `.env` ชี้ไปที่ DB นั้น (เช่น `host.docker.internal` หรือชื่อ container/IP):

```env
DB_HOST=host.docker.internal
DB_USER=postgres
DB_PASSWORD=your_password
DB_NAME=ivap_dev
```

จากนั้นรันคำสั่ง deploy เดิม — service `db` จะยังถูกสร้างแต่ api/worker จะเชื่อมไปที่ DB ตาม DB_HOST (ถ้าไม่ต้องการรัน container db เลย ต้องแยกใช้โปรเจกต์ที่ตัด db ออก หรือใช้ profile)

---

## สิ่งที่ต้องเตรียมบน Server

### 1. Linux Server

- แนะนำ: **Ubuntu 22.04 LTS** หรือ **Debian 12**
- RAM: อย่างน้อย **4GB** (ถ้ามี ML/GPU ใช้เพิ่มตาม workload)
- Disk: อย่างน้อย **20GB** สำหรับ app + images + ข้อมูล

### 2. ติดตั้ง Docker และ Docker Compose

```bash
# อัปเดตและติดตั้ง Docker (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

ตรวจสอบ:

```bash
docker --version
docker compose version
```

### 3. โคลนโปรเจกต์ขึ้น Server

```bash
cd /opt   # หรือโฟลเดอร์ที่ต้องการ
sudo git clone <URL_REPO_IVAP> ivap
cd ivap
sudo chown -R $USER:$USER .
```

หรืออัปโหลดโฟลเดอร์โปรเจกต์ (รวม `IVAP_SERVICE`, `IVAP_WEB`, `docker-compose.prod.yml`) ไปไว้ที่ server แล้ว `cd` เข้าไปที่ root โปรเจกต์

---

## ไฟล์และโฟลเดอร์ที่เกี่ยวข้อง

| ไฟล์/โฟลเดอร์ | ความหมาย |
|----------------|----------|
| `docker-compose.prod.yml` | ใช้สำหรับ production (รวม web + db + api + worker + beat) |
| `docker-compose.yml` | ใช้สำหรับ dev (ไม่มี web, มี volume mount โค้ด) |
| `IVAP_SERVICE/Dockerfile` | Build image Backend (FastAPI) |
| `IVAP_SERVICE/scripts/docker-entrypoint.sh` | รอ DB → รัน `alembic upgrade head` → แล้วค่อย start uvicorn (ใช้กับ service `api`) |
| `IVAP_WEB/Dockerfile` | Build Angular แล้ว serve ด้วย Nginx |
| `IVAP_WEB/nginx.docker.conf` | Nginx ใน Docker ให้ frontend และ proxy `/api/` ไปที่ `api:8000` |
| `.env.prod` (สร้างเอง) | ตัวแปร environment สำหรับ production (ดูหัวข้อถัดไป) |

---

## ขั้นตอนการ Deploy

### ขั้นที่ 1: สร้างไฟล์ Environment

ที่ root โปรเจกต์ (เดียวกับ `docker-compose.prod.yml`):

```bash
cp IVAP_SERVICE/env.production.example .env.prod
nano .env.prod   # หรือ vi / vim
```

แก้ค่าให้ตรงกับ server จริง โดยเฉพาะ:

- `DB_PASSWORD` — รหัสผ่าน PostgreSQL (ต้องตั้ง)
- `SECRET_KEY` — คีย์สำหรับ JWT (ต้องตั้ง, ควรสุ่มยาวๆ)
- `CORS_ORIGINS` — โดเมนที่อนุญาต (เช่น `https://yourdomain.com` หรือ `http://IP_SERVER`)

ตัวอย่างค่าที่ต้องมีใน `.env.prod`:

```env
DB_USER=postgres
DB_PASSWORD=your_strong_db_password
DB_NAME=ivap_dev
SECRET_KEY=your_very_long_random_secret_key_here
CORS_ORIGINS=http://localhost,http://127.0.0.1,http://YOUR_SERVER_IP,https://yourdomain.com
```

บันทึกแล้วออกจาก editor

### ขั้นที่ 2: Build และรันด้วย Docker Compose (Production)

```bash
cd /opt/ivap   # หรือ path ที่วางโปรเจกต์

# Build images และรันทุก service
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

- `--build` จะ build image ใหม่จาก `IVAP_SERVICE/Dockerfile` และ `IVAP_WEB/Dockerfile`  
- ครั้งแรกอาจใช้เวลา (โดยเฉพาะ build Angular)

### ขั้นที่ 3: ตรวจสอบว่า Container ทำงานครบ

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
```

ควรเห็น `ivap_db`, `ivap_redis`, `ivap_api`, `ivap_worker`, `ivap_beat`, `ivap_web` อยู่ในสถานะ Up

ดู log ถ้ามีปัญหา:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f api
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f web
```

### ขั้นที่ 4: ทดสอบการเข้าใช้งาน

- เปิดเบราว์เซอร์: `http://IP_SERVER` หรือ `http://yourdomain.com`  
- ควรเห็นหน้าเว็บ IVAP และเรียก API ผ่าน Nginx ได้ (path `/api/` ถูก proxy ไปที่ backend อัตโนมัติ)

---

## การตั้งค่า Environment

ตัวแปรสำคัญใน `.env.prod` (หรือไฟล์ที่ส่งให้ `--env-file`):

| ตัวแปร | ความหมาย | ตัวอย่าง |
|--------|----------|----------|
| `DB_USER` | User PostgreSQL | postgres |
| `DB_PASSWORD` | รหัสผ่าน DB (ต้องตั้ง) | strong_password |
| `DB_NAME` | ชื่อ database | ivap_dev |
| `SECRET_KEY` | คีย์สำหรับ JWT (ต้องตั้ง) | สุ่มยาว 32+ ตัวอักษร |
| `CORS_ORIGINS` | โดเมนที่อนุญาต CORS | http://IP,https://domain.com |
| `AI_SERVICE_URL` | URL AI microservice (prod ใช้ default) | http://ai_engine:5000 |

รายละเอียดเพิ่มเติมดูได้ที่ `IVAP_SERVICE/env.production.example`

---

## Frontend และ API URL

- ตอน build production ของ Angular จะใช้ `environment.prod.ts` ซึ่งอาจตั้ง `apiUrl` เป็นโดเมนเต็ม (เช่น `https://ivap.tech/api/v1`)
- ถ้า deploy Docker โดยเข้าเว็บผ่าน **IP หรือ domain อื่น** (ไม่ใช่โดเมนใน `environment.prod.ts`) แนะนำให้ใช้ **relative URL** เพื่อให้เรียก API ผ่าน Nginx เดียวกันได้โดยไม่ติด CORS:

แก้ไฟล์ `IVAP_WEB/src/environments/environment.prod.ts`:

```ts
export const environment = {
  production: true,
  apiUrl: '/api/v1',        // ใช้ relative เพื่อให้ Nginx proxy ไปที่ api
  baseUrl: '/',
  googleMapsApiKey: 'YOUR_GOOGLE_MAPS_API_KEY_HERE'
};
```

จากนั้น build ใหม่และ deploy ใหม่ (หรือ build image ใหม่แล้ว `docker compose ... up -d --build`)

---

## ลบของเก่าออกเพื่อสร้างใหม่

ถ้าต้องการลบ containers / networks / volumes ของ IVAP ออกแล้วรันใหม่ทั้งหมด:

```powershell
# ไปที่ root โปรเจกต์
cd d:\Project\myProject\IVAP_PROJECT

# 1) หยุดและลบ containers + network (ไม่ลบ volume)
docker compose -f docker-compose.prod.yml --env-file .env.local down

# ลบ stack (รวม db, redis, api, worker, beat, web)
docker compose -f docker-compose.prod.yml --env-file .env.local down

# 2) (ถ้าต้องการ) ลบ volume ข้อมูล DB ด้วย — ครั้งต่อไปจะได้ DB เปล่า
docker compose -f docker-compose.prod.yml --env-file .env.local down -v

# 3) (ถ้าต้องการ) ลบ image IVAP เพื่อ build ใหม่ทั้งหมด
docker rmi ivap_api:latest ivap_web:latest 2>$null; echo "Done"
```

จากนั้นสร้างใหม่:

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local up -d --build
```

---

## คำสั่งที่ใช้บ่อย

```bash
# ดูสถานะทุก service
docker compose -f docker-compose.prod.yml --env-file .env.prod ps

# ดู log แบบ realtime
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f

# หยุดทุก service
docker compose -f docker-compose.prod.yml --env-file .env.prod down

# เริ่มใหม่ (ไม่ลบ volume ข้อมูล DB)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d

# Build ใหม่แล้วเริ่ม (หลังแก้โค้ด)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build

# เข้า shell ใน container api (รัน migration เองถ้าต้องการ)
docker compose -f docker-compose.prod.yml --env-file .env.prod exec api sh
# จากนั้นใน container: alembic upgrade head
```

---

## การอัปเดตระบบ

1. ดึงโค้ดล่าสุด (หรืออัปโหลดโค้ดใหม่) ที่ root โปรเจกต์  
2. Build ใหม่และ restart เฉพาะ service ที่เปลี่ยน:

```bash
# อัปเดตทั้ง backend และ frontend
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build api worker beat web
```

ถ้าแก้เฉพาะ Backend:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build api worker beat
```

ถ้าแก้เฉพาะ Frontend:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build web
```

- การรัน `api` ครั้งแรกหลัง deploy จะรัน `alembic upgrade head` ผ่าน entrypoint ให้อัตโนมัติ

---

## พื้นที่ดิสก์ — ไฟล์/โฟลเดอร์ที่ใช้พื้นที่มาก

Drive เต็มมักมาจากโฟลเดอร์/ข้อมูลเหล่านี้ (สร้างจากก่อนหน้า):

| ตำแหน่ง | อธิบาย | วิธีลบ/ลดพื้นที่ |
|--------|--------|-------------------|
| **Docker (ภาพรวม)** | Images, build cache, volumes | ดูด้านล่าง |
| **`D:\...\IVAP_PROJECT\node_modules`** | npm ของ root โปรเจกต์ | `Remove-Item -Recurse -Force node_modules` (แล้วรัน `npm install` เมื่อต้องใช้) |
| **`IVAP_WEB\node_modules`** | npm ของ Angular | `cd IVAP_WEB; Remove-Item -Recurse -Force node_modules` (แล้ว `npm ci` เมื่อต้อง build) |
| **`IVAP_WEB\dist`** | ผล build Angular | ลบได้: `Remove-Item -Recurse -Force IVAP_WEB\dist` |
| **`IVAP_WEB\.angular`** | cache ของ Angular build | ลบได้: `Remove-Item -Recurse -Force IVAP_WEB\.angular` |
| **`IVAP_SERVICE\venv` หรือ `.venv`** | Python virtualenv | ลบได้ (แล้วสร้างใหม่ด้วย `python -m venv venv` เมื่อต้องรัน backend) |
| **`IVAP_SERVICE\__pycache__`** | Python bytecode cache | ลบได้ทั้งโปรเจกต์: `Get-ChildItem -Recurse -Directory __pycache__ \| Remove-Item -Recurse -Force` |
| **`IVAP_SERVICE\data`** | ข้อมูลอัปโหลด/รันไทม์ | ลบได้ถ้าไม่ต้องการเก็บ |
| **`IVAP_SERVICE\logs`** | ไฟล์ log | ลบได้ |
| **`IVAP_SERVICE\*.pt`** (รวม root โปรเจกต์) | ไฟล์ model (YOLO ฯลฯ) | ใหญ่หลายร้อย MB — ย้าย/ลบได้ถ้าไม่ใช้ |
| **Root: `yolo26n.pt`, `yolov8n.pt`, `yolov8s.pt`** | ไฟล์ model ที่ root | เหมือนด้านบน |

### ลดพื้นที่ Docker (images, cache, volumes)

รันใน PowerShell:

```powershell
# ดูพื้นที่ที่ Docker ใช้
docker system df

# ลบ containers ที่หยุดแล้ว + networks ที่ไม่ใช้
docker system prune -f

# ลบ images ที่ไม่มี container อ้างอิง (รวม ivap_api, ivap_web ถ้าไม่มี container ใช้)
docker image prune -a -f

# ลบ build cache
docker builder prune -f

# ลบ volumes ที่ไม่มี container ใช้ (รวม postgres_data ถ้าไม่มี container ใช้แล้ว)
docker volume prune -f

# ลบทุกอย่างที่ไม่ได้ใช้ (ระวัง: จะลบ volumes ด้วย — ข้อมูล DB ใน volume จะหาย)
docker system prune -a --volumes -f
```

ถ้าใช้ DB ภายนอก (ตั้ง DB_HOST) แล้ว container `db` ของ IVAP ไม่ได้ใช้ — ยังรันอยู่แต่ api/worker จะไม่เชื่อมกับมัน; volume `postgres_data` ใช้เมื่อใช้ DB ใน stack

---

## ปัญหาและแนวทางแก้

### Container `api` ไม่ขึ้น / Restart บ่อย

1. **ดู log ก่อน**
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local logs api --tail 80
   ```
2. **เช็ค DB_HOST**
   - ค่าเริ่มต้น **`DB_HOST=db`** (ใช้ DB ใน stack) — ไม่ต้องตั้งใน .env ก็ได้
   - ถ้าใช้ **DB แยก/ภายนอก**: ตั้ง **`DB_HOST=host.docker.internal`** หรือชื่อ container/IP
   ถ้าใส่ผิด api จะรอ DB ไม่เจอแล้ว exit

3. **เช็ค user/password/DB name** — ต้องตรงกับที่ตั้งใน container DB (postgres / localdev123 / ivap_dev ถ้าใช้ค่าในคู่มือ)

4. **ถ้า log ขึ้น `exec ... no such file or directory`** — สคริปต์ entrypoint เป็น CRLF: build image ใหม่ (`docker compose ... build api --no-cache`) หรือดูหัวข้อ “ลบของเก่าแล้วสร้างใหม่”

5. **เช็ค DB สุขภาพ**: `docker compose -f docker-compose.prod.yml exec db pg_isready -U postgres`

### Migration ไม่รันหรือ error

- เข้า container api: `docker compose -f docker-compose.prod.yml exec api sh`
- รันเอง: `alembic upgrade head`
- ดู error จาก Alembic แล้วแก้ (เช่น connection string, สิทธิ์ DB)

**ถ้า error: "Multiple head revisions are present for given argument 'head'"**

- แปลว่า migration มีหลาย head (หลาย branch ไม่ได้ merge) โปรเจกต์มี merge migration `merge_all_heads` ใน `IVAP_SERVICE/migrations/versions/` แล้ว — ให้ **build image api ใหม่** แล้วรัน stack ใหม่:
  ```powershell
  docker compose -f docker-compose.prod.yml --env-file .env.local build api --no-cache
  docker compose -f docker-compose.prod.yml --env-file .env.local up -d
  ```
  หลัง merge แล้ว `alembic upgrade head` จะชี้ไปที่ revision เดียว (merge_all_heads)

### http://localhost/api/v1/... ได้ 502 Bad Gateway

- **ความหมาย:** Nginx (ivap_web) โปรxy ไปที่ backend (ivap_api) แล้วไม่ได้รับคำตอบ — มักเพราะ **api ไม่รันหรือยังไม่ฟังพอร์ต 8000**
- **เช็คสถานะ api**
  ```powershell
  docker compose -f docker-compose.prod.yml --env-file .env.local ps
  ```
  ถ้า **ivap_api** เป็น Exited / Restarting แปลว่า api ล้มหรือยัง start ไม่สำเร็จ
- **ดู log api**
  ```powershell
  docker compose -f docker-compose.prod.yml --env-file .env.local logs api --tail 80
  ```
  แก้ตาม error (เช่น DB เชื่อมไม่ได้, migration error, Python error) แล้วรัน `up -d api` ใหม่
- **ให้ api รันก่อนแล้วค่อยเรียก** — หลัง `up -d` รอ 1–2 นาทีให้ api รอ DB + รัน migration + start uvicorn แล้วค่อยเปิด http://localhost

### เว็บขึ้นแต่เรียก API ไม่ได้ (404 / CORS)

- ตรวจว่า `ivap_web` ใช้ `nginx.docker.conf` ที่ proxy `/api/` ไปที่ `http://api:8000`
- ตรวจว่า frontend ใช้ `apiUrl: '/api/v1'` (relative) ถ้าเข้าเว็บผ่าน IP/domain ที่ไม่ตรงกับที่ตั้งใน CORS

### ต้องการใช้ GPU บน Server

- ใช้ `IVAP_SERVICE/Dockerfile.gpu` แทน `Dockerfile` สำหรับ service `api` (และ worker ถ้าใช้)
- บน server ต้องติดตั้ง NVIDIA Driver และ NVIDIA Container Toolkit
- ใน `docker-compose.prod.yml` สำหรับ service ที่ใช้ GPU เพิ่ม:
  - `deploy:
        resources:
          reservations:
            devices:
              - driver: nvidia
                count: 1
                capabilities: [gpu]`

### นำ backup DB มาใส่ (Restore จากไฟล์ .sql)

ใช้เมื่อมีไฟล์ dump จาก pg_dump (เช่น `backup_data.sql`) และต้องการ restore เข้า DB ของ IVAP

1. **รัน stack ให้ DB ทำงานก่อน** (ถ้าใช้ Docker):
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local up -d
   ```
2. **รันสคริปต์ restore** (จาก root โปรเจกต์):
   ```powershell
   cd D:\Project\myProject\IVAP_PROJECT
   .\scripts\restore-db-from-backup.ps1 -BackupPath "C:\Users\...\Downloads\backup_data.sql" -Docker
   ```
   - **-Docker** = restore เข้า container **ivap_db** (ใช้เมื่อรัน DB ใน stack)
   - ไม่ใส่ **-Docker** = เชื่อม localhost พอร์ต 5433 (ต้องมี psql และตั้ง DB_PASSWORD)
3. สคริปต์จะลบบรรทัด `\restrict` / `\unrestrict` ในไฟล์ backup อัตโนมัติ (ไม่ใช่คำสั่งมาตรฐาน psql) แล้ว DROP/CREATE database ตาม DB_NAME ใน `.env.local` แล้ว restore
4. หลัง restore เสร็จ รีสตาร์ท api ถ้าต้องการ: `docker compose -f docker-compose.prod.yml --env-file .env.local restart api`

**หมายเหตุ:** Backup ที่ dump ด้วย owner `ivap_user` ใช้ได้กับ `.env.local` ที่มี `DB_USER=ivap_user` และ `DB_NAME` ตรงกับ database ที่จะ restore (เช่น `ivap_dev`)  
รหัสใน `.env` ถ้ามีอักขระพิเศษเช่น `@` ใช้ **%40** (เช่น `XSw21qAZ%40123`) — สคริปต์ restore จะตั้งรหัสใน DB เป็นค่า decode แล้วให้ตรงกับที่ API ส่ง

### Login ไม่ได้ (401) — รีเซ็ตรหัส admin เมื่อรัน Docker

เมื่อรันแอปด้วย Docker การ login ใช้ **DB ที่ container api เชื่อม** (เช่น `db:5432/ivap_dev`) ไม่ใช่ DB ที่ `.env` บนเครื่องชี้ (เช่น `localhost:5432/ivap_dev`) ดังนั้น **ต้องรีเซ็ตรหัส *ภายใน* container api** เพื่อให้อัปเดต DB ตัวเดียวกับที่ API ใช้:

1. **รีเซ็ตรหัส admin เป็น Admin@123** (จาก root โปรเจกต์):
   ```powershell
   docker compose -f docker-compose.yml exec api python -m scripts.reset_admin_password_after_restore --username admin --password Admin@123
   ```
   หรือถ้าใช้ prod compose:
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.local exec api python -m scripts.reset_admin_password_after_restore --username admin --password Admin@123
   ```
2. **ถ้าขึ้นว่า "User 'admin' not found"** แปลว่า DB ยังไม่มี user admin (เช่น volume ใหม่): สร้างข้อมูลเริ่มต้นก่อน แล้วค่อยรีเซ็ตรหัส:
   ```powershell
   docker compose -f docker-compose.yml exec api python -m scripts.seed_mock_data
   ```
   จากนั้น login ได้ด้วย **admin / admin123** หรือรันคำสั่งรีเซ็ตรหัสด้านบนเพื่อใช้ **admin / Admin@123**

### API connect ไม่ได้ / ivap_api Restarting (password authentication failed)

- **สาเหตุ:** รหัสใน PostgreSQL ไม่ตรงกับที่ API ส่ง — API/asyncpg จะ **decode** รหัสจาก URL (เช่น %40 → @) ดังนั้นรหัสใน DB ต้องเป็นค่า **หลัง decode**
- **แก้ครั้งเดียว (หลัง restore หรือถ้าเคยตั้งรหัสแบบมี % ใน .env):** ตั้งรหัส role ใน DB ให้เป็นค่า decode แล้ว แล้ว restart api
  ```powershell
  # ใช้รหัสจริงหลัง decode (เช่น .env มี XSw21qAZ%40123 แปลว่า รหัสจริงคือ XSw21qAZ@123)
  docker exec -e PGPASSWORD=XSw21qAZ%40123 ivap_db psql -U ivap_user -d postgres -c "ALTER ROLE ivap_user PASSWORD 'XSw21qAZ@123';"
  docker compose -f docker-compose.prod.yml --env-file .env.local restart api
  ```
  ถ้า container มีแค่ `postgres` (ไม่มี ivap_user) ใช้ `-U postgres` แทน `-U ivap_user`
- **ถ้ารัน restore ใหม่:** สคริปต์ `restore-db-from-backup.ps1` ตั้งรหัส role เป็นค่า decode แล้วให้อัตโนมัติ ไม่ต้องรัน ALTER ด้านบน

### ข้อมูล DB หายหลัง restart

- ต้องใช้ **volume** สำหรับ PostgreSQL (ใน `docker-compose.prod.yml` มี `postgres_data` อยู่แล้ว)
- อย่าใช้ `docker compose down -v` เว้นแต่จะต้องการลบ volume จริงๆ

---

## สรุป Checklist ก่อน Deploy

- [ ] Server เป็น Linux (แนะนำ Ubuntu 22.04)
- [ ] ติดตั้ง Docker และ Docker Compose แล้ว
- [ ] โคลน/อัปโหลดโปรเจกต์ครบ (IVAP_SERVICE, IVAP_WEB, docker-compose.prod.yml)
- [ ] สร้าง `.env.prod` จาก `env.production.example` และตั้ง `DB_PASSWORD`, `SECRET_KEY`, `CORS_ORIGINS`
- [ ] (ถ้าเข้าเว็บผ่าน IP/domain อื่น) แก้ `environment.prod.ts` ให้ `apiUrl: '/api/v1'` แล้ว build ใหม่
- [ ] รัน: `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build` (รวม DB ใน stack; ตั้ง DB_PASSWORD, SECRET_KEY ใน .env.prod)
- [ ] ตรวจ `docker compose ... ps` และทดสอบเปิดเว็บ + เรียก API

เมื่อทำครบตามนี้ ระบบจะ deploy ไปทั้งหมดรวมถึง Database (PostgreSQL + pgvector) บน Linux ด้วย Docker ได้ครบชุด

---

## เอกสารที่เกี่ยวข้อง

| เอกสาร | คำอธิบาย |
|--------|----------|
| `IVAP_AI_SERVICE/README.md` | สัญญา API ของ AI microservice (Face, PPE, Object detection), Environment, วิธีรัน |
| `IVAP_SERVICE/docs/AI_MICROSERVICE_AND_DEPS.md` | เมื่อใช้ microservice แล้ว API ต้องโหลด ML deps ไหม, โหมด API slim (ลดพื้นที่) |
| `scripts/restore-db-from-backup.ps1` | Restore DB จาก backup; หลัง restore รีเซ็ตรหัส admin ใน container api |
| `IVAP_SERVICE/scripts/reset_admin_password_after_restore.py` | รีเซ็ตรหัส admin — ต้องรัน *ใน container api* เมื่อใช้ Docker |

---

**อัปเดตล่าสุด:** มกราคม 2026
