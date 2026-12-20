# ภาพหน้าจอ (Snapshots) สำหรับ Product Hub

วางไฟล์ภาพในโฟลเดอร์นี้ แล้วรีเฟรช `ivap-product-overview.html`

## ชื่อไฟล์

ใช้ **`{id}.png`** หรือ **`{id}.webp`** ตรงกับ `id` ใน `SCREENS` ในไฟล์ HTML (เช่น `dashboard.png`, `pipelines.png`)

ดูรายการ `id` ทั้งหมดได้ที่ส่วน **หน้าจอระบบ** ใน Product Hub หรือค้นหา `id:` ใน `ivap-product-overview.html` · รายละเอียดเต็ม: [docs/screens/](../screens/README.md)

## วิธีถ่ายภาพ

### อัตโนมัติ (Playwright)

```powershell
# ค่าเริ่มต้น: content only + dark
.\scripts\capture-product-hub-screenshots.ps1

# แคป id เดียว (หลังแก้ layout) — ใช้ dev server ที่มีโค้ดล่าสุด
cd scripts\product-hub-screenshots
$env:IVAP_RETRY_IDS='pipelines'
$env:IVAP_BASE_URL='http://127.0.0.1:4203'
$env:IVAP_CHROME_CHANNEL='chrome'
node retry-screens.mjs

# ธีมสว่าง (ชุด snapshot ปัจจุบันใน repo)
.\scripts\capture-product-hub-screenshots.ps1 -Light
```

ดูรายละเอียดใน [../README.md](../README.md)

### ด้วยมือ

1. รัน stack: `docker compose up -d` หรือ `nx serve frontend` + API ที่ :8000
2. Login ตาม [AGENTS.md](../../../AGENTS.md) (เช่น `admin@acmemfg.com` / `password123`)
3. เปิดแต่ละ route ในตารางด้านล่าง → จับภาพ **เฉพาะ `#main-content`** (tenant/superadmin) หรือ viewport/full-page สำหรับ public
4. บันทึกเป็น PNG ชื่อตาม `id`
5. ธีม: **light** เป็นค่าปัจจุบันของชุด snapshot ใน repo (แคปด้วย `-Light`); ธีมมืดใช้ค่าเริ่มต้นสคริปต์หรือ `IVAP_THEME=dark`

## Route สำหรับ Public (ไม่ต้อง login)

| id | URL |
|----|-----|
| landing | `/` (full-page screenshot) |
| login | `/login` |
| register | `/register` |
| forgot-password | `/forgot-password` |
| sso-complete | `/auth/sso-complete` (transient — ไม่แคปอัตโนมัติ) |
| error-403 | `/error/403` |
| error-500 | `/error/500` |
| error-404 | URL ไม่มีในระบบ (wildcard `**`) |

## Route สำหรับ Tenant (Acme)

| id | URL (ตัวอย่าง) |
|----|----------------|
| dashboard | `/app/dashboard` |
| analytics | `/app/analytics` |
| events | `/app/events` |
| command-center | `/app/command-center/map` |
| live-wall | `/app/command-center/wall` (legacy `/app/live/wall` redirects) |
| playback | `/app/live/playback` |
| live-stream | `/app/live/{pipelineId}` (pipeline running) |
| face-monitor | `/app/face-monitor` |
| cameras-list | `/app/cameras/list` |
| cameras-health | `/app/cameras/health` |
| camera-ingest | `/app/cameras/ingest/{feedId}` (browser camera) |
| pipelines | `/app/pipelines` |
| locations | `/app/locations` |
| emap | `/app/locations/{id}/map` |
| algorithms | `/app/algorithms` |
| ai-models | `/app/ai-models` |
| users | `/app/users` |
| face-enroll | `/app/users/{id}/face` |
| company | `/app/company` |
| ai-studio-playground | `/app/ai-studio/playground` |
| ai-studio-datasets | `/app/ai-studio/datasets` |
| ai-studio-training | `/app/ai-studio/training` |
| ai-studio-compare | `/app/ai-studio/compare` |
| ai-studio-drift-alerts | `/app/ai-studio/drift-alerts` |
| settings-notifications | `/app/settings/notifications` |
| settings-ai | `/app/settings/ai` |
| settings-security | `/app/settings/security` |
| settings-retention | `/app/settings/retention` |
| settings-worker | `/app/settings/worker` |
| settings-api-keys | `/app/settings/api-keys` |
| settings-data-exports | `/app/settings/data-exports` |
| settings-delivery-logs | `/app/settings/delivery-logs` |
| settings-integration | `/app/settings/integration` |
| settings-enterprise | `/app/settings/enterprise` |
| profile | `/app/profile` |

## Superadmin

| id | URL |
|----|-----|
| superadmin-companies | `/superadmin/companies` |
| superadmin-users | `/superadmin/users` |
| superadmin-models | `/superadmin/models` |
| superadmin-observability | `/superadmin/observability` |
| superadmin-logs | `/superadmin/logs` |
| superadmin-audit | `/superadmin/audit-logs` |
| superadmin-flags | `/superadmin/feature-flags` |
| superadmin-docs | `/superadmin/docs/product-overview` |

## หมายเหตุ

- ไฟล์ภาพไม่บังคับ commit — ทีมอาจเก็บใน shared drive แล้ว copy มาที่นี่ locally
- ถ้าไม่มีไฟล์ HTML จะแสดง placeholder อัตโนมัติ
- `camera-ingest` ข้ามอัตโนมัติถ้า seed ไม่มีกล้อง `browser://`
- Detail routes (`datasets/:id`, `training/:id`, `annotate/:imageIndex`) ไม่มี id แยกใน Hub — ดู [docs/screens/](../screens/README.md)

