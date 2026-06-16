# ภาพหน้าจอ (Snapshots) สำหรับ Product Hub

วางไฟล์ภาพในโฟลเดอร์นี้ แล้วรีเฟรช `ivap-product-overview.html`

## ชื่อไฟล์

ใช้ **`{id}.png`** หรือ **`{id}.webp`** ตรงกับ `id` ใน `SCREENS` ในไฟล์ HTML (เช่น `dashboard.png`, `pipelines.png`)

ดูรายการ `id` ทั้งหมดได้ที่ส่วน **หน้าจอระบบ** ใน Product Hub หรือค้นหา `id:` ใน `ivap-product-overview.html` · รายละเอียดเต็ม: [docs/screens/](../screens/README.md)

## วิธีถ่ายภาพ

### อัตโนมัติ (Playwright)

```powershell
.\scripts\capture-product-hub-screenshots.ps1
```

ดูรายละเอียดใน [../README.md](../README.md)

### ด้วยมือ

1. รัน stack: `docker compose up -d` หรือ `nx serve frontend` + API ที่ :8000
2. Login ตาม [AGENTS.md](../../../AGENTS.md) (เช่น `admin@acmemfg.com` / `password123`)
3. เปิดแต่ละ route ในตารางด้านล่าง → จับภาพเต็มหน้าจอ (1920×1080 หรือ 1440×900)
4. บันทึกเป็น PNG ชื่อตาม `id`
5. ธีม **dark** (ค่าเริ่มต้น IVAP) — ถ้าถ่าย light ให้ระบุใน README ทีม

## Route สำหรับ Public (ไม่ต้อง login)

| id | URL |
|----|-----|
| landing | `/` (full-page screenshot) |
| login | `/login` |

รายละเอียดเต็ม: [docs/screens/](../screens/README.md)

## Route สำหรับ Tenant (Acme)

| id | URL (ตัวอย่าง) |
|----|----------------|
| dashboard | `/app/dashboard` |
| analytics | `/app/analytics` |
| events | `/app/events` |
| live-overview | `/app/live/overview` |
| live-wall | `/app/live/wall` |
| playback | `/app/live/playback` |
| live-stream | `/app/live/{pipelineId}` (pipeline running) |
| face-monitor | `/app/face-monitor` |
| cameras-list | `/app/cameras/list` |
| cameras-health | `/app/cameras/health` |
| pipelines | `/app/pipelines` |
| locations | `/app/locations` |
| emap | `/app/locations/{id}/map` |
| algorithms | `/app/algorithms` |
| ai-models | `/app/ai-models` |
| users | `/app/users` |
| face-enroll | `/app/users/{id}/face` |
| ai-studio-playground | `/app/ai-studio/playground` |
| ai-studio-datasets | `/app/ai-studio/datasets` |
| ai-studio-training | `/app/ai-studio/training` |
| settings-notifications | `/app/settings/notifications` |
| settings-integration | `/app/settings/integration` |
| settings-enterprise | `/app/settings/enterprise` |

## Superadmin

| id | URL |
|----|-----|
| superadmin-companies | `/superadmin/companies` |
| superadmin-users | `/superadmin/users` |
| superadmin-models | `/superadmin/models` |
| superadmin-observability | `/superadmin/observability` |
| superadmin-audit | `/superadmin/audit-logs` |
| superadmin-flags | `/superadmin/feature-flags` |

## หมายเหตุ

- ไฟล์ภาพไม่บังคับ commit — ทีมอาจเก็บใน shared drive แล้ว copy มาที่นี่ locally
- ถ้าไม่มีไฟล์ HTML จะแสดง placeholder อัตโนมัติ
