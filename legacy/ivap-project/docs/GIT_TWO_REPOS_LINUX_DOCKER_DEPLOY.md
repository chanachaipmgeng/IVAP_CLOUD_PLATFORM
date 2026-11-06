# เซ็ต Git บน Linux Server — โปรเจกต์แยก 2 Repo (หน้าบ้าน + API) + Docker

เอกสารนี้อธิบายวิธีเซ็ต Git บน Linux server เมื่อ **Frontend (IVAP_WEB)** กับ **API (IVAP_SERVICE)** อยู่คนละ Git repo และต้องการ deploy ด้วย Docker แบบรวม stack เดียว

---

## สรุปภาพรวม

| ลำดับ | ขั้นตอน |
|-------|---------|
| 1 | เตรียม Linux Server + ติดตั้ง Git และ Docker |
| 2 | สร้างโฟลเดอร์ deploy และโคลน 2 repo ให้โครงสร้างตรงกับ docker-compose |
| 3 | (ถ้ามี) โคลน repo อื่นที่จำเป็น เช่น IVAP_AI_SERVICE หรือใช้รวมใน repo API |
| 4 | สร้าง `.env.prod` และไฟล์ร่วม (docker-compose, scripts, backup_data.sql) |
| 5 | Build และรันด้วย Docker Compose |
| 6 | ตั้งค่า Deploy อัตโนมัติ (pull + rebuild) ถ้าต้องการ |

---

## โครงสร้างที่ Docker Compose ต้องการ

ไฟล์ `docker-compose.prod.yml` คาดว่า root โปรเจกต์มีโครงสร้างแบบนี้:

```
/opt/ivap/                          # root deploy (ตั้งชื่ออะไรก็ได้)
├── docker-compose.prod.yml
├── .env.prod
├── backup_data.sql
├── scripts/
│   └── db-init/
│       ├── 01-create-ivap-user.sh
│       └── 02-restore-backup.sh
├── IVAP_WEB/                       # จาก repo หน้าบ้าน
│   ├── Dockerfile
│   ├── src/
│   └── ...
├── IVAP_SERVICE/                   # จาก repo API
│   ├── Dockerfile
│   ├── src/
│   └── ...
└── IVAP_AI_SERVICE/                # จาก repo AI หรือรวมใน API repo
    ├── Dockerfile
    └── ...
```

ดังนั้นบน server เราจะสร้าง **โฟลเดอร์ deploy เดียว** แล้วโคลนแต่ละ repo ลงไปใน path ตามด้านบน (หรือใช้สคริปต์รวมโครงสร้างจาก 2 repo).

---

## ขั้นที่ 1: เตรียม Linux Server — ติดตั้ง Git และ Docker

### 1.1 อัปเดตและติดตั้ง Git

```bash
sudo apt-get update
sudo apt-get install -y git
git --version
```

### 1.2 ติดตั้ง Docker และ Docker Compose

```bash
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Ubuntu
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Debian ใช้บรรทัดนี้แทน:
# echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

ตรวจสอบ:

```bash
docker --version
docker compose version
```

(ถ้าต้องการรัน Docker โดยไม่ต้อง sudo: `sudo usermod -aG docker $USER` แล้ว logout/login ใหม่)

### 1.3 ตั้งค่า Git (ใช้กับ clone/pull)

```bash
git config --global user.name "Deploy Server"
git config --global user.email "deploy@yourdomain.com"
```

ถ้า repo เป็น private (GitHub/GitLab):

- **HTTPS:** ใช้ Personal Access Token แทนรหัสผ่าน
- **SSH:** สร้าง key บน server แล้วเพิ่ม public key ใน GitHub/GitLab

```bash
# สร้าง SSH key (กด Enter ผ่านทุกคำถามถ้าไม่ต้องการ passphrase)
ssh-keygen -t ed25519 -C "server-deploy" -f ~/.ssh/id_ed25519_deploy -N ""
cat ~/.ssh/id_ed25519_deploy.pub
# นำ output ไปเพิ่มใน GitHub/GitLab → Settings → SSH Keys
```

---

## ขั้นที่ 2: สร้างโฟลเดอร์ Deploy และโคลน 2 Repo

มี 2 แนวทางหลัก

### วิธี A: โคลนแยก repo ลง path ตรงกับชื่อโฟลเดอร์ (แนะนำ)

สร้างโฟลเดอร์ deploy แล้วโคลน **Frontend** กับ **API** ไปที่ path ที่ `docker-compose.prod.yml` อ้างถึง

```bash
# สร้างโฟลเดอร์หลัก (เช่น /opt/ivap)
sudo mkdir -p /opt/ivap
cd /opt/ivap
sudo chown -R $USER:$USER .

# โคลน repo หน้าบ้าน → IVAP_WEB
git clone <URL_REPO_FRONTEND> IVAP_WEB
# ตัวอย่าง: git clone https://github.com/your-org/ivap-web.git IVAP_WEB
# หรือ SSH: git clone git@github.com:your-org/ivap-web.git IVAP_WEB

# โคลน repo API → IVAP_SERVICE
git clone <URL_REPO_API> IVAP_SERVICE
# ตัวอย่าง: git clone https://github.com/your-org/ivap-api.git IVAP_SERVICE
```

ถ้ามี **IVAP_AI_SERVICE** แยก repo อีกอัน:

```bash
git clone <URL_REPO_AI> IVAP_AI_SERVICE
```

จากนั้นต้องมีไฟล์ **ร่วม** อยู่ที่ root (`/opt/ivap`) ด้วย เพราะอยู่คนละ repo:

- `docker-compose.prod.yml`
- `.env.prod` (สร้างเอง ไม่ commit)
- `backup_data.sql` (ถ้าใช้ DB ใน stack + init จาก backup)
- `scripts/db-init/*.sh`

ตัวเลือกสำหรับไฟล์ร่วม:

1. **Repo ที่ 3 (deploy/orchestration):** สร้าง repo เล็กๆ เก็บแค่ `docker-compose.prod.yml`, `scripts/db-init`, ตัวอย่าง `.env.prod.example` แล้วโคลนลง `/opt/ivap` ก่อน แล้วค่อยโคลน IVAP_WEB / IVAP_SERVICE ลงไป (ระวังไม่ให้ทับโฟลเดอร์ที่มีอยู่)
2. **คัดลอกจากเครื่องคุณ:** ใช้ `scp` หรือ `rsync` เอาเฉพาะไฟล์ร่วมจากเครื่อง dev ขึ้น server ไปไว้ที่ `/opt/ivap`
3. **เก็บใน repo ใด repo หนึ่ง:** เช่น เก็บ `docker-compose.prod.yml` และ `scripts/` ใน repo API แล้วโคลน API เป็น `IVAP_SERVICE` จากนั้น **คัดลอก** (หรือ symlink) ไฟล์ compose + scripts ขึ้นหนึ่งระดับไปที่ `/opt/ivap`

ตัวอย่างถ้าเก็บ docker-compose + scripts ไว้ใน repo API (โคลนเป็น IVAP_SERVICE):

```bash
cd /opt/ivap
cp IVAP_SERVICE/docker-compose.prod.yml .
cp IVAP_SERVICE/scripts/db-init/*.sh scripts/db-init/   # สร้าง scripts/db-init ก่อน
# และ copy backup_data.sql ถ้ามีใน repo API
```

หรือถ้ามี **repo ที่ 3 ชื่อ ivap-deploy** ที่มีโครงสร้างแบบนี้:

```
ivap-deploy/
├── docker-compose.prod.yml
├── .env.prod.example
├── backup_data.sql
└── scripts/
    └── db-init/
        ├── 01-create-ivap-user.sh
        └── 02-restore-backup.sh
```

บน server:

```bash
cd /opt
git clone <URL_REPO_IVAP_DEPLOY> ivap
cd ivap
git clone <URL_REPO_FRONTEND> IVAP_WEB
git clone <URL_REPO_API> IVAP_SERVICE
# ถ้ามี: git clone <URL_REPO_AI> IVAP_AI_SERVICE
```

จะได้โครงสร้างครบตามที่ Docker ต้องการ

---

## ขั้นที่ 3: ไฟล์ร่วมและ IVAP_AI_SERVICE

- ให้แน่ใจว่ามี `scripts/db-init/*.sh` และ `docker-compose.prod.yml` ที่ root
- ถ้าใช้ DB ใน stack และต้องการ restore จาก `backup_data.sql` ต้องมีไฟล์นี้ที่ root ด้วย
- แก้ line endings ของสคริปต์ (ถ้าเคยใช้บน Windows):

```bash
cd /opt/ivap
sed -i 's/\r$//' scripts/db-init/*.sh
chmod +x scripts/db-init/*.sh
```

---

## ขั้นที่ 4: สร้างไฟล์ .env.prod

ที่ root โปรเจกต์ (`/opt/ivap`):

```bash
cd /opt/ivap
cp .env.prod.example .env.prod
# หรือ copy จาก IVAP_SERVICE: cp IVAP_SERVICE/env.production .env.prod
nano .env.prod
```

ตั้งค่าที่จำเป็นอย่างน้อย:

```env
DB_USER=ivap_user
DB_PASSWORD=ตั้งรหัสผ่านที่แข็งแรง
DB_NAME=ivap_prod
SECRET_KEY=ตั้งคีย์ยาวๆ สุ่ม 32 ตัวอักษรขึ้นไป
CORS_ORIGINS=http://YOUR_SERVER_IP,https://yourdomain.com,http://localhost
```

บันทึกแล้วออก (nano: `Ctrl+O`, Enter, `Ctrl+X`)

---

## ขั้นที่ 5: Build และรัน Docker Compose

ยังอยู่ที่ `/opt/ivap`:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

ครั้งแรกอาจใช้เวลา 5–15 นาที (build Angular + Python)

ตรวจสอบ:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f api
```

เปิดเบราว์เซอร์ที่ `http://YOUR_SERVER_IP`

---

## ขั้นที่ 6: อัปเดตโค้ดเมื่อมี commit ใหม่ (2 repo)

เมื่อแก้ frontend หรือ API ใน repo ของมัน แล้วต้องการ deploy ใหม่บน server:

```bash
cd /opt/ivap

# อัปเดตหน้าบ้าน
cd IVAP_WEB && git pull && cd ..

# อัปเดต API
cd IVAP_SERVICE && git pull && cd ..

# (ถ้ามี) อัปเดต AI service
# cd IVAP_AI_SERVICE && git pull && cd ..

# Build ใหม่และ restart เฉพาะ service ที่เปลี่ยน หรือทั้งหมด
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
# หรือ rebuild เฉพาะ web: --build web
# หรือเฉพาะ api/worker/beat: --build api worker beat
```

---

## สคริปต์ Deploy อัตโนมัติ (เลือกใช้)

สร้างไฟล์ `/opt/ivap/deploy.sh` สำหรับ pull ทั้ง 2 repo แล้ว rebuild:

```bash
#!/bin/bash
set -e
cd /opt/ivap

echo "Pull IVAP_WEB..."
git -C IVAP_WEB pull

echo "Pull IVAP_SERVICE..."
git -C IVAP_SERVICE pull

# ถ้ามี IVAP_AI_SERVICE
# git -C IVAP_AI_SERVICE pull

echo "Rebuild and restart..."
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build

echo "Done."
```

แล้วให้สิทธิ์รัน:

```bash
chmod +x /opt/ivap/deploy.sh
```

รันเมื่อต้องการอัปเดต:

```bash
/opt/ivap/deploy.sh
```

จะตั้ง cron หรือ webhook เรียกสคริปต์นี้ก็ได้ (ระวังเรื่องสิทธิ์และ path)

---

## สรุป Checklist

- [ ] Linux server พร้อม, ติดตั้ง Git + Docker (+ Docker Compose plugin)
- [ ] ตั้งค่า Git (และ SSH key ถ้าใช้ repo private)
- [ ] สร้างโฟลเดอร์ deploy (เช่น `/opt/ivap`)
- [ ] โคลน repo หน้าบ้าน → `IVAP_WEB`
- [ ] โคลน repo API → `IVAP_SERVICE`
- [ ] (ถ้ามี) โคลน AI → `IVAP_AI_SERVICE`
- [ ] มี `docker-compose.prod.yml`, `scripts/db-init`, `backup_data.sql` (ถ้าต้องการ) ที่ root
- [ ] สร้าง `.env.prod` และตั้ง `DB_PASSWORD`, `SECRET_KEY`, `CORS_ORIGINS`
- [ ] แก้ line endings และ chmod สคริปต์ใน `scripts/db-init`
- [ ] รัน `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`
- [ ] ตรวจ `docker compose ... ps` และทดสอบเว็บ + API

รายละเอียดเพิ่มเติม (DB, migration, ปัญหาที่พบบ่อย): ดูใน `docs/DOCKER_DEPLOYMENT_GUIDE.md` และ `docs/LINUX_SERVER_DEPLOY_STEPS.md`
