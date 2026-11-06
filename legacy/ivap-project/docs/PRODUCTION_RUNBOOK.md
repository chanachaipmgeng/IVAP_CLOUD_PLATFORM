# Production Runbook (IVAP)

เอกสารอ้างอิงสั้นๆ สำหรับ deploy และแก้ปัญหาบน server — รายละเอียดขั้นตอนติดตั้งเต็มอยู่ที่ [LINUX_SERVER_DEPLOY_STEPS.md](./LINUX_SERVER_DEPLOY_STEPS.md)

---

## คำสั่ง Compose ที่ต้องจำ

รากโปรเจกต์ (โฟลเดอร์ที่มี `docker-compose.prod.yml`):

```bash
# Production — ต้องมี --env-file .env.prod ทุกครั้ง
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f api --tail 100
```

Development บนเครื่อง (Windows/Linux):

```bash
docker compose --env-file .env.local up -d
```

---

## Environment

| บริบท | ไฟล์ env | หมายเหตุ |
|--------|-----------|----------|
| Server จริง | `.env.prod` | อย่าใช้ `.env.local`; อย่า commit รหัสผ่าน |
| เครื่อง dev | `.env.local` | ใช้กับ `docker compose --env-file .env.local` |

ค่าที่จำเป็นใน production: `DB_PASSWORD`, `SECRET_KEY`, `CORS_ORIGINS` — ดู `.env.prod.example`

---

## โมเดล AI (PPE / YOLO) บน Production

- Image ของ `api` **ไม่รวม** ไฟล์ `.pt` / โฟลเดอร์ `models` เพราะถูกตัดใน `IVAP_SERVICE/.dockerignore`
- `docker-compose.prod.yml` mount `./IVAP_SERVICE/models:/app/models:ro` ให้ **api** และ **worker**
- บน server ต้องมีไฟล์จริง เช่น `IVAP_SERVICE/models/ppe_detection.pt`
- ตรวจใน container:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod exec api ls -la /app/models
```

ถ้าไม่มีโมเดล API จะ fallback เป็น mock และ response อาจมี `model_type: "mock"`

---

## Rate limiting และ HTTP 429

เมื่อ `ENVIRONMENT=production` จะเปิด `RateLimitMiddleware` (ดู `IVAP_SERVICE/src/main.py`)

- ค่าเริ่มต้นปรับใน `settings.py`: `RATE_LIMIT_REQUESTS_PER_MINUTE`, `RATE_LIMIT_REQUESTS_PER_HOUR`, `RATE_LIMIT_REQUESTS_PER_DAY`
- Path ที่ **ไม่นับ** ใน global limit เริ่มต้น: prefix ใน `RATE_LIMIT_EXEMPT_PATH_PREFIXES` (ค่าเริ่มต้นรวม `/api/v1/ai-models/`) เพื่อรองรับ PPE ที่ยิงถี่
- Override ได้ใน `.env.prod` — ดู `.env.prod.example`

ถ้ายังได้ 429: ตรวจว่าเป็นฝั่ง API (ข้อความ `Rate limit exceeded`) หรือ reverse proxy / Cloudflare

---

## PostgreSQL (Docker)

- รหัสใน `POSTGRES_*` ต้องตรงกับ `DATABASE_URL` / `DB_*` ที่ API ใช้
- ถ้าเปลี่ยนรหัสหลัง init ครั้งแรก ต้องลบ volume แล้ว up ใหม่ หรือ `ALTER USER` ใน DB
- Dev compose: healthcheck ใช้ `pg_isready -U $$POSTGRES_USER` ให้ตรงกับ `DB_USER` ที่ไม่ใช่ `postgres`

---

## Restore ฐานข้อมูล

- Linux server: `scripts/restore-db-from-backup.sh` และขั้นตอนใน [LINUX_SERVER_DEPLOY_STEPS.md](./LINUX_SERVER_DEPLOY_STEPS.md#รัน-restore-backup-บน-server)
- Dump จาก `pg_dump` ท้ายไฟล์อาจมี `ALTER DEFAULT PRIVILEGES FOR ROLE postgres` — ถ้า container ไม่มี role `postgres` จะ error ท้ายไฟล์ได้โดยไม่กระทบข้อมูลหลัก

---

## เอกสารที่เกี่ยวข้อง

- [LINUX_SERVER_DEPLOY_STEPS.md](./LINUX_SERVER_DEPLOY_STEPS.md) — ติดตั้ง server ตั้งแต่ต้น
- [DOCKER_DEPLOYMENT_GUIDE.md](./DOCKER_DEPLOYMENT_GUIDE.md) — รายละเอียด Docker / DB ภายนอก / troubleshooting
