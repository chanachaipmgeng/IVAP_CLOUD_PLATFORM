# Docker: โครง Compose และ Workflow เมื่อมีโค้ดใหม่

เอกสารนี้สรุป**ไฟล์ compose**, **แยกงาน API / ai_engine**, **หลัง `git pull` ต้องทำอะไร** (Production vs Dev), และ **GPU** — ใช้คู่กับ [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md) สำหรับขั้นตอน deploy แบบละเอียด

---

## สารบัญ

0. [ทดสอบบนเครื่องตัวเองทีละขั้น (Windows / PowerShell)](#0-ทดสอบบนเครื่องตัวเองทีละขั้น-windows--powershell)
1. [ไฟล์ Compose ที่ root โปรเจกต์](#1-ไฟล์-compose-ที่-root-โปรเจกต์)
2. [แบบ A — Production (image บรรจุโค้ด)](#2-แบบ-a--production-image-บรรจุโค้ด)
3. [แบบ B — Dev / Staging (mount โค้ด + reload)](#3-แบบ-b--dev--staging-mount-โค้ด--reload)
4. [แยกงานหนักไป ai_engine และการ build แยก service](#4-แยกงานหนักไป-ai_engine-และการ-build-แยก-service)
5. [รันบน Server พร้อม GPU](#5-รันบน-server-พร้อม-gpu)
6. [โหมด API Mini / Slim / Dev เร็ว](#6-โหมด-api-mini--slim--dev-เร็ว)
7. [Reload / โมเดลใน memory และ GPU](#7-reload--โมเดลใน-memory-และ-gpu)

---

## 0. ทดสอบบนเครื่องตัวเองทีละขั้น (Windows / PowerShell)

ใช้เมื่อต้องการ**ลองรัน Docker stack บนเครื่องเรา**ก่อนขึ้น server จริง — ทำตามลำดับ ข้ามขั้นที่ทำไปแล้วได้

### ก่อนเริ่ม

- ติดตั้ง **Docker Desktop** แล้วเปิดโปรแกรมให้สถานะ Running
- เปิด **PowerShell** หรือ Terminal ใน Cursor

### ขั้นที่ 1 — เข้าโฟลเดอร์โปรเจกต์

```powershell
cd D:\Project\myProject\IVAP_PROJECT_MINI
```

(ถ้าโปรเจกต์อยู่คนละ path ให้แก้ให้ตรงเครื่องคุณ)

### ขั้นที่ 2 — ไฟล์ environment

- ถ้ายังไม่มี `.env.local` ให้คัดลอกจากตัวอย่างแล้วแก้ค่าให้ครบอย่างน้อย **`DB_PASSWORD`** และ **`SECRET_KEY`**

```powershell
Copy-Item .env.local.example .env.local
notepad .env.local
```

- สำหรับ **`docker-compose.prod.yml`** ใน service **api/worker** จะประกอบ `DATABASE_URL` ให้ชี้ host ชื่อ **`db`** (container ใน network เดียวกัน) — ไม่ใช้ `127.0.0.1` ภายใน container  
- ตั้งใน `.env.local` อย่างน้อย: **`DB_PASSWORD`**, **`SECRET_KEY`**, **`CORS_ORIGINS`** และถ้าต้องการ: `DB_USER`, `DB_NAME` (ดูรายละเอียดเพิ่มใน [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md))

### ขั้นที่ 3 — ตรวจว่าไฟล์ compose ถูกต้อง (ไม่สตาร์ท container)

**แบบ A — จำลอง production บนเครื่อง (แนะนำสำหรับทดสอบ deploy เต็มรูปแบบ)**

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local config --quiet
```

ถ้าไม่มี error = ไฟล์ merge กับ env ผ่าน

**แบบ B — stack พัฒนา (include จาก `compose/stack/`, มี mount โค้ด + reload)**

```powershell
docker compose -f docker-compose.yml config --quiet
```

### ขั้นที่ 4 — เช็คพอร์ตว่าง (ลดปัญหา bind failed)

บนเครื่องทดสอบควรว่างโดยประมาณ:

| พอร์ต | ใช้กับ (แบบ prod ในเอกสาร) |
|--------|------------------------------|
| **80** | Web (nginx) |
| **5433** | PostgreSQL (host → container 5432) |
| **6379** | Redis |
| **8000** | API |
| **5000** | ai_engine |

ถ้าชน พอร์ตให้หยุดโปรแกรมที่ใช้พอร์ตนั้น หรือแก้ mapping ใน compose (ขั้นสูง)

### ขั้นที่ 5 — สตาร์ท stack (ครั้งแรกจะ build นาน)

**แบบ A — production-like**

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local up -d --build
```

**แบบ B — dev stack**

```powershell
docker compose up -d --build
```

รอจน build เสร็จ (ครั้งแรกอาจ 10–30 นาทีขึ้นกับเครื่อง)

### ขั้นที่ 6 — ดูสถานะ container

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local ps
```

หรือถ้าใช้แบบ B:

```powershell
docker compose ps
```

ทุก service ที่สำคัญควรเป็น `running` (หรือ `healthy` ถ้ามี healthcheck)

### ขั้นที่ 7 — ทดสอบ HTTP เบื้องต้น

ใน PowerShell:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/health" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:5000/health" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1/" -UseBasicParsing
```

- **8000** = API  
- **5000** = ai_engine  
- **80** = Web (ใช้ `http://127.0.0.1/`)

### Swagger `/docs` ขึ้น Failed to fetch (CORS / network)

มักเกิดเมื่อ **OpenAPI `servers[0]` ชี้ URL ที่เบราว์เซอร์เข้าไม่ถึง** (เช่น `http://api:8000`) เพราะอยู่หลัง Nginx แต่ไม่ส่ง `X-Forwarded-Proto` / `Host` ให้ Uvicorn

**ทำในโปรเจกต์ (หลัง deploy รอบนี้):**

1. **API (prod)** ใช้ Uvicorn พร้อม `--proxy-headers` และ `--forwarded-allow-ips` แล้วใน `docker-compose.prod.yml`
2. **Nginx เว็บ (พอร์ต 80)** proxy `/docs`, `/redoc`, `/openapi.json` มาที่ API แล้วใน `IVAP_WEB/nginx.docker.conf` — rebuild image `web`
3. ถ้ายังผิด ให้ตั้งใน `.env.prod`: `PUBLIC_OPENAPI_SERVER_URL=https://โดเมนจริงของ-API` (ไม่มี slash ท้าย)
4. ตั้ง `CORS_ORIGINS` ใน `.env.prod` ให้มี origin ที่ตรงกับ URL ที่เปิดหน้า docs (ไม่มี slash ท้าย; รวม `https://...` ของโดเมนที่เปิด Swagger)
5. **service `api`** ใน `docker-compose.prod.yml` ใช้ `env_file: .env.prod` เพื่อให้ `CORS_ORIGINS` / `PUBLIC_OPENAPI_SERVER_URL` เข้า container ตรงกับไฟล์ — หลังแก้ `.env.prod` ให้ `docker compose ... restart api`

**Nginx หน้า server จริง** ต้องมีอย่างน้อย: `proxy_set_header Host $host;`, `X-Forwarded-Proto $scheme;`, `X-Forwarded-For` ไปยัง upstream API

### ขั้นที่ 8 — ดู log เมื่อมีปัญหา

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local logs api --tail 100
docker compose -f docker-compose.prod.yml --env-file .env.local logs db --tail 50
```

(ถ้าใช้แบบ B ให้ตัด `-f docker-compose.prod.yml --env-file .env.local` ออก เหลือ `docker compose logs ...`)

**`ivap_db` unhealthy / init ล้ม:** ดู `docker logs ivap_db` — ถ้ามี `cannot execute: required file not found` กับไฟล์ใน `scripts/db-init/*.sh` มักเป็นเพราะสคริปต์เป็น **CRLF (Windows)**; เก็บเป็น **LF** (โปรเจกต์มี `.gitattributes` สำหรับ `*.sh`) แล้วถ้า volume DB ถูกสร้างครั้งแรกตอน init พัง ให้ `down -v` แล้ว `up` ใหม่เพื่อรัน init ใหม่

### ขั้นที่ 9 — หยุด stack เมื่อทดสอบเสร็จ

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local down
```

ถ้าต้องการลบ volume DB ด้วย (ข้อมูลหาย): เติม `-v` — ใช้เฉพาะเมื่อตั้งใจเริ่ม DB ใหม่

```powershell
docker compose -f docker-compose.prod.yml --env-file .env.local down -v
```

---

### เลือกแบบไหนดี?

| แบบ | เหมาะกับ |
|-----|-----------|
| **A — prod + `.env.local`** | อยากเห็นพฤติกรรมใกล้ production (ไม่ mount โค้ดเข้า API), ทดสอบก่อนขึ้น server |
| **B — `docker-compose.yml`** | พัฒนาแก้ API บ่อย — `git pull` / แก้ไฟล์แล้ว reload ได้โดยไม่ build ซ้ำ (หลัง image มีแล้ว) |

รายละเอียดเพิ่ม (restore DB, CORS, ปัญหา locale): [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md)

---

## 1. ไฟล์ Compose ที่ root โปรเจกต์

| ไฟล์ | บทบาท |
|------|--------|
| **`docker-compose.yml`** | Dev stack หลัก — กำหนด services ทั้งหมดในไฟล์เดียว: **db+redis**, **ai_engine**, **api+worker+beat**, **web** (หมายเหตุ: `compose/stack/` มีชิ้นส่วนแยกสำหรับรันเป็นชุดย่อย) |
| **`docker-compose.prod.yml`** | Production ครบ stack (ไม่ใช้ `include`) — image บรรจุโค้ด, ไม่ mount โค้ด API |
| **`docker-compose.prod.gpu.yml`** | Override ร่วมกับ prod — API ใช้ `Dockerfile.gpu` + ส่ง NVIDIA GPU เข้า **api** และ **ai_engine** |
| **`docker-compose.slim.yml`** | Override API/worker เป็น `Dockerfile.slim` + `API_PROFILE` เริ่มต้น mini |
| **`docker-compose.api-dev.yml`** | Override คำสั่ง API เป็น `uvicorn --reload` ละเอียด + `WATCHFILES_FORCE_POLLING` |
| **`docker-compose.database.yml`** | รันเฉพาะ PostgreSQL (pgvector) — ใช้เมื่อต้องการ DB แยก |

คำสั่ง dev เต็ม stack:

```bash
docker compose up -d --build
```

คำสั่ง production:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

---

## 2. แบบ A — Production (image บรรจุโค้ด)

**ลักษณะ:** โค้ดถูก copy เข้า image ตอน `build` — **`git pull` บน host ไม่เปลี่ยนโค้ดใน container**

หลัง `git pull` ต้อง **build image ใหม่** ของ service ที่โค้ดเปลี่ยน แล้ว **up** ใหม่

### อัปเดตทั้ง stack

```bash
cd /path/to/IVAP_PROJECT_MINI
git pull
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

### อัปเดตเฉพาะบาง service (ประหยัดเวลา)

```bash
git pull

# เฉพาะ API + Celery (ใช้ image เดียวกัน ivap_api:latest)
docker compose -f docker-compose.prod.yml --env-file .env.prod build api worker beat
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d api worker beat

# เฉพาะ AI microservice
docker compose -f docker-compose.prod.yml --env-file .env.prod build ai_engine
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d ai_engine

# เฉพาะ Frontend
docker compose -f docker-compose.prod.yml --env-file .env.prod build web
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d web
```

### เมื่อไหร่ต้อง build ใหม่

- เปลี่ยนโค้ดใน `IVAP_SERVICE`, `IVAP_WEB`, `IVAP_AI_SERVICE`
- เปลี่ยน `Dockerfile`, `pyproject.toml`, `requirements*.txt` ของ service นั้น

---

## 3. แบบ B — Dev / Staging (mount โค้ด + reload)

**ลักษณะ:** `volumes` ผูก `./IVAP_SERVICE:/app` (และโฟลเดอร์อื่นตาม compose) — **`git pull` แล้วโค้ดใน container อัปเดตทันที**

### หลัง `git pull` (แก้แค่ `.py` / ส่วนใหญ่ของโค้ด)

- API ใช้ `uvicorn --reload` → มัก **reload อัตโนมัติ** ไม่ต้อง build
- ถ้า reload ไม่ทำงาน: `docker compose restart api`

### Worker / Beat

ไม่มี `--reload` ตามค่าเริ่มต้น — ถ้าแก้โค้ด Celery:

```bash
docker compose restart worker beat
```

### เมื่อไหร่ต้อง `build` ในแบบ B

- เปลี่ยน **dependencies** (`pyproject.toml`, `Dockerfile`, `requirements`)
- ครั้งแรกยังไม่มี image

```bash
docker compose build api worker beat
docker compose up -d api worker beat
```

### สคริปต์ช่วย (ไม่ rebuild เมื่อแก้แค่โค้ด)

- Windows: [`scripts/docker-api-quick.ps1`](../scripts/docker-api-quick.ps1)
- Linux/macOS: [`scripts/docker-api-quick.sh`](../scripts/docker-api-quick.sh)

ดูคอมเมนต์ใน [`docker-compose.api-dev.yml`](../docker-compose.api-dev.yml) สำหรับการรวมไฟล์ `-f` กับ slim

---

## 4. แยกงานหนักไป ai_engine และการ build แยก service

| เป้าหมาย | คำอธิบาย |
|----------|----------|
| **Inference หนัก** | ให้ทำที่ **ai_engine** — API ตั้ง `AI_SERVICE_URL=http://ai_engine:5000` แล้วเรียก HTTP |
| **ลดขนาด / เวลา build API** | ใช้ [`docker-compose.slim.yml`](../docker-compose.slim.yml) + โหมด `API_PROFILE=mini` (ดู `IVAP_SERVICE/env.example`) |
| **แยกความถี่ rebuild** | แก้เฉพาะ AI → `build ai_engine` เท่านั้น; แก่เฉพาะ business logic API → `build api` (บางลงเมื่อใช้ slim) |

**หมายเหตุ:** ในแบบ Production แบบไม่ mount — ถ้าต้องการ deploy โค้ด API ใหม่ **ยังต้อง build image API** อยู่ดี แต่ build จะ**เร็วขึ้น**เมื่อ API ไม่บรรจุ ML หนักทั้งก้อน

---

## 5. รันบน Server พร้อม GPU

### ความต้องการบน host

- NVIDIA Driver (`nvidia-smi` ใช้ได้)
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
- ทดสอบ:  
  `docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu22.04 nvidia-smi`

### คำสั่ง stack production + GPU

```bash
cd /path/to/IVAP_PROJECT_MINI
docker compose -f docker-compose.prod.yml -f docker-compose.prod.gpu.yml --env-file .env.prod up -d --build
```

- **api** สร้างจาก **`IVAP_SERVICE/Dockerfile.gpu`** (PyTorch CUDA)
- **ai_engine** ได้รับ GPU device จาก compose — ถ้า image AI ยังติดตั้ง PyTorch แบบ CPU อยู่ จะยังไม่ใช้ GPU จนกว่าจะปรับ `IVAP_AI_SERVICE` ให้ใช้ torch+cuda ใน image

รายละเอียด service และพอร์ตดูใน [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md)

---

## 6. โหมด API Mini / Slim / Dev เร็ว

| การตั้งค่า | คำสั่งตัวอย่าง |
|-----------|----------------|
| API image เบา + router น้อย (mini) | `docker compose -f docker-compose.yml -f docker-compose.slim.yml up -d --build` และตั้ง `API_PROFILE=mini` ใน env (ค่าเริ่มต้นใน slim) |
| Dev API แก้บ่อย ลด rebuild | `docker compose -f docker-compose.yml -f docker-compose.api-dev.yml up -d api --no-build` (หลัง build ครั้งแรก) |

---

## 7. Reload / โมเดลใน memory และ GPU

- **`uvicorn --reload`:** เมื่อ reload โปรเซส Python **เริ่มใหม่** — โมเดลที่โหลดใน RAM/GPU **ใน process นั้นหาย** แล้วโหลดใหม่ตามการตั้งค่า (ค่าเริ่มต้น `EAGER_LOAD_AI_MODELS=false` = โหลดเมื่อมี request แรกหลังรีสตาร์ท)
- **Production ไม่ reload:** จนกว่าจะ **restart container** หรือ **deploy image ใหม่**
- **แยก ai_engine:** รีสตาร์ทแค่ API ไม่รีสตาร์ท ai_engine → โมเดลใน **ai_engine** อาจยังอยู่ (ขึ้นกับว่ามีการรีสตาร์ท container นั้นหรือไม่)

---

## สรุปเปรียบเทียบสั้นๆ

| | แบบ A Production | แบบ B Dev (mount + reload) |
|--|----------------|----------------------------|
| หลัง `git pull` | ต้อง **build + up** service ที่เปลี่ยน (หรือทั้ง stack) | ส่วนใหญ่ **ไม่ build** — reload หรือ `restart` |
| เหมาะกับ | Server จริง, immutable image | พัฒนาบนเครื่อง / staging ที่ยอม mount โค้ด |
| โค้ดใน container | อยู่ใน image | อ่านจากโฟลเดอร์บน host |

---

**อ้างอิงเพิ่มเติม:** [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md) · [`IVAP_SERVICE/docs/AI_MICROSERVICE_AND_DEPS.md`](../IVAP_SERVICE/docs/AI_MICROSERVICE_AND_DEPS.md) · [`IVAP_AI_SERVICE/README.md`](../IVAP_AI_SERVICE/README.md)
