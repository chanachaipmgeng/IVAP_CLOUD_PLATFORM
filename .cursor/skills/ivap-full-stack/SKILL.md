---
name: ivap-full-stack
description: ทักษะสำหรับพัฒนา Full-stack (Angular Frontend, FastAPI Backend, AI Worker) รวมถึง Checklist และ UI Standards
---
# IVAP Full-stack Skill

ทักษะและการตรวจสอบสำหรับ Agent ในการพัฒนาโปรเจกต์ AI Vision (IVAP) 

## 1. Frontend UI Chrome Standards (Angular 21 + Material 3)

เมื่อสร้างหรือแก้ไขหน้าจอ (Components) ต้องปฏิบัติตาม M3 Standards:
- **Layout:** ใช้ `ivap-app-shell` และ `.ivap-panel`
- **Dialogs:** ใช้ Host class `ivap-m3-native` สำหรับ Dialog เสมอ และปุ่ม Cancel ใช้ `mat-stroked-button`
- **Animation:** ห้ามใช้ Cyber-border ใน App Shell, ให้ใช้ Hybrid motion ผ่าน `html.ivap-brand-motion` และ `brand-motion.scss`
- **Components:** ใช้ `app-view-toggle`, `app-ivap-paginator`, `app-statistics-card`
- **Forms:** ฟิลด์ที่ใช้ Filter ให้ใช้ `IvapFormFieldDirective` หรือ `ivapField="toolbar"` (หลีกเลี่ยงการใช้ `<app-ivap-form-field>` ตรงๆ ใน Toolbar)

## 2. Navigation Hubs Checklist

หน้าจอหลักที่มี Left Section Rail (เช่น Live, Cameras, AI Studio, Superadmin ops):
- [ ] ใช้ `ivap-section-rail` ในการแสดงเมนูด้านซ้าย
- [ ] สำหรับหน้า Settings ให้ใช้ `SettingsPageService` เพื่อจัดการ Child routes (`/app/settings/*`)
- [ ] สำหรับหน้า Pipeline ให้ใช้ Sidebar ควบคู่กับ Pipeline stream

## 3. Data Integration Checklist

สำหรับการเชื่อมต่อระบบภายนอก:
- [ ] Outbound webhooks & Kafka (ต้องมี Delivery logs)
- [ ] รองรับ Multipart / S3 Media upload
- [ ] อ่านรายละเอียดเพิ่มเติมได้ที่ `docs/data-integration-blueprint.md`

## 4. AI Pipelines Checklist (ROI & Bulk Actions)

เมื่อทำ UX เกี่ยวกับ Cameras และ Pipelines:
- [ ] เน้นการวัด ROI (Return on Investment) ที่ฝั่ง Pipelines
- [ ] ต้องรองรับ Bulk Action / Duplicate / Export
- [ ] อ่านรายละเอียดเพิ่มเติมที่ `docs/ไปป์ไลน์-UX-และ-ROI.md`

## 5. Runtime Feature Flags & Per-tenant Overrides

สำหรับ flag ที่ปรับพฤติกรรม runtime (ไม่ใช่ build-time):
- [ ] Frontend อ่านผ่าน `SystemFeaturesService` (`GET /system/features`) — seed ด้วย safe defaults, ใช้ signal `features()` / `ensureLoaded()`
- [ ] `GET /system/features` เป็น **optional-auth**: anonymous = platform defaults (env); authenticated = merge `Company.feature_overrides` (whitelist `OVERRIDABLE_FEATURE_KEYS` ใน `system_features.py`, **bool-only**) ทับ env defaults
- [ ] login/SSO ต้อง `systemFeatures.refresh()` และ logout ต้อง `systemFeatures.reset()` (ทำใน `AuthService`) ไม่งั้น override ของ tenant จะไม่มีผล/ค้างข้ามผู้ใช้
- [ ] ตั้ง/แก้ override ที่ superadmin company dialog แบบ tri-state (Inherit/On/Off) → `PUT /superadmin/companies/{id}`
- [ ] เพิ่ม feature ที่ override ได้: ต้องแก้ **ทั้ง** whitelist ฝั่ง backend และรายการใน dialog ให้ตรงกัน

## การอัปเดตแผนงาน
เมื่อพัฒนาฟีเจอร์ใดๆ สำเร็จตามแผน Go-live อย่าลืมเข้าไปอัปเดตไฟล์ `docs/plan-hub/kanban-data.json` ด้วยการเปลี่ยนสถานะเป็น "done" และขยับค่า `_version` (Timestamp) เพื่อให้ Agent และผู้ใช้มีข้อมูลตรงกัน
