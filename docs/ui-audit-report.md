# รายงาน UI Audit (อัตโนมัติ)

**วันที่:** 2026-07-02
**Viewport:** 1440×900 · **Base:** http://localhost:4200

## สรุป

| หมวด | จำนวนหน้า | error | warn | info |
|------|-----------|-------|------|------|
| tenant | 27 | 0 | 0 | 45 |
| superadmin | 6 | 0 | 0 | 5 |

## หน้าที่ควรปรับ (เรียงตามความรุนแรง)

### ai-models — `/app/ai-models`
![ai-models](docs/ui-audit-screenshots/ai-models.png)

- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล
- **info** `disabled-cta`: science ทดสอบโมเดล

### ai-studio-training — `/app/ai-studio/training`
![ai-studio-training](docs/ui-audit-screenshots/ai-studio-training.png)

- **info** `disabled-cta`: model_training เริ่มงานเทรน
- **info** `disabled-cta`: restore
- **info** `disabled-cta`: restore

### pipelines **P0** — `/app/pipelines`
![pipelines](docs/ui-audit-screenshots/pipelines.png)

- **info** `disabled-cta`: add_circle สร้างไปป์ไลน์ใหม่
- **info** `dialog-disabled`: saveบันทึกไปป์ไลน์

### settings-integration — `/app/settings/integration`
![settings-integration](docs/ui-audit-screenshots/settings-integration.png)

- **info** `disabled-cta`: add เพิ่มปลายทางใหม่
- **info** `disabled-cta`: save บันทึก

### login **P0** — `/login`
![login](docs/ui-audit-screenshots/login.png)

- **info** `disabled-cta`: login เข้าสู่ระบบ

### dashboard — `/app/dashboard`
![dashboard](docs/ui-audit-screenshots/dashboard.png)

- **info** `disabled-cta`: chevron_right

### analytics — `/app/analytics`
![analytics](docs/ui-audit-screenshots/analytics.png)

- **info** `disabled-cta`: picture_as_pdf ส่งออก PDF

### face-monitor — `/app/face-monitor`
![face-monitor](docs/ui-audit-screenshots/face-monitor.png)

- **info** `disabled-cta`: play_arrow เริ่มส่งภาพ

### cameras-list **P0** — `/app/cameras/list`
![cameras-list](docs/ui-audit-screenshots/cameras-list.png)

- **info** `disabled-cta`: videocam เพิ่มกล้อง

### locations **P0** — `/app/locations`
![locations](docs/ui-audit-screenshots/locations.png)

- **info** `disabled-cta`: add_location เพิ่มพื้นที่

### algorithms — `/app/algorithms`
![algorithms](docs/ui-audit-screenshots/algorithms.png)

- **info** `disabled-cta`: chevron_right

### users — `/app/users`
![users](docs/ui-audit-screenshots/users.png)

- **info** `disabled-cta`: person_add เพิ่มผู้ใช้

### company — `/app/company`
![company](docs/ui-audit-screenshots/company.png)

- **info** `disabled-cta`: save บันทึกข้อมูลบริษัท

### ai-studio-playground — `/app/ai-studio/playground`
![ai-studio-playground](docs/ui-audit-screenshots/ai-studio-playground.png)

- **info** `disabled-cta`: play_arrowรัน inference

### ai-studio-datasets — `/app/ai-studio/datasets`
![ai-studio-datasets](docs/ui-audit-screenshots/ai-studio-datasets.png)

- **info** `disabled-cta`: create_new_folder สร้างชุดข้อมูล

### settings-notifications **P0** — `/app/settings/notifications`
![settings-notifications](docs/ui-audit-screenshots/settings-notifications.png)

- **info** `disabled-cta`: save บันทึกการแจ้งเตือน

### settings-ai — `/app/settings/ai`
![settings-ai](docs/ui-audit-screenshots/settings-ai.png)

- **info** `disabled-cta`: save บันทึกค่า AI

### settings-security — `/app/settings/security`
![settings-security](docs/ui-audit-screenshots/settings-security.png)

- **info** `disabled-cta`: save บันทึกนโยบายเซสชัน

### settings-retention — `/app/settings/retention`
![settings-retention](docs/ui-audit-screenshots/settings-retention.png)

- **info** `disabled-cta`: save บันทึกการเก็บข้อมูล

### settings-enterprise — `/app/settings/enterprise`
![settings-enterprise](docs/ui-audit-screenshots/settings-enterprise.png)

- **info** `disabled-cta`: ขอส่งออก

### settings-api-keys — `/app/settings/api-keys`
![settings-api-keys](docs/ui-audit-screenshots/settings-api-keys.png)

- **info** `disabled-cta`: add สร้าง

### live-stream **P0** — `/app/live/b454db3f-dec9-40de-bc31-8171b4a6bf74`
![live-stream](docs/ui-audit-screenshots/live-stream.png)

- **info** `disabled-cta`: play_arrow เริ่มส่งภาพ

### superadmin-companies **P0** — `/superadmin/companies`
![superadmin-companies](docs/ui-audit-screenshots/superadmin-companies.png)

- **info** `disabled-cta`: add_business เพิ่มบริษัท

### superadmin-users — `/superadmin/users`
![superadmin-users](docs/ui-audit-screenshots/superadmin-users.png)

- **info** `disabled-cta`: person_add เพิ่มผู้ใช้

### superadmin-models **P0** — `/superadmin/models`
![superadmin-models](docs/ui-audit-screenshots/superadmin-models.png)

- **info** `disabled-cta`: upload อัปโหลดโมเดล

### superadmin-observability — `/superadmin/observability`
![superadmin-observability](docs/ui-audit-screenshots/superadmin-observability.png)

- **info** `disabled-cta`: memory รีโหลดโมเดล

### superadmin-audit — `/superadmin/audit-logs`
![superadmin-audit](docs/ui-audit-screenshots/superadmin-audit.png)

- **info** `disabled-cta`: filter_alt ใช้ตัวกรอง

## หน้าที่ไม่พบปัญหา (automated checks)

- events (`/app/events`)
- live-overview (`/app/live/overview`)
- live-wall (`/app/live/wall`)
- playback (`/app/live/playback`)
- cameras-health (`/app/cameras/health`)
- emap (`/app/locations/e84d4d27-92b3-496a-821d-48f130232ced/map`)
- superadmin-flags (`/superadmin/feature-flags`)