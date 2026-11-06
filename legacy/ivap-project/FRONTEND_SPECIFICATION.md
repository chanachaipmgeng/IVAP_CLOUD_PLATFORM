# รายละเอียดหน้าจอและการทำงาน Frontend (IVAP_WEB)

เอกสารนี้รวบรวมรายละเอียดของหน้าจอ (Screens) และเส้นทาง (Routes) ทั้งหมดในโปรเจ็ค `IVAP_WEB` ซึ่งพัฒนาด้วย Angular 20

## 1. โครงสร้าง Routing หลัก (Main Routing)

Application แบ่งออกเป็นส่วนหลักๆ ดังนี้:

| Route Prefix | Module / Area | รายละเอียด |
| :--- | :--- | :--- |
| `/` | **Landing / Public** | หน้าแรก, การลงทะเบียนสาธารณะ |
| `/portal` | **Portal (Main App)** | ระบบหลักสำหรับผู้ใช้งานทั่วไปและ Admin องค์กร |
| `/super` | **Super Admin** | ระบบสำหรับผู้ดูแลระบบสูงสุด (System Owner) |
| `/kiosk` | **Kiosk** | หน้าจอสำหรับอุปกรณ์ Kiosk |
| `/error` | **Error Pages** | หน้าแสดงข้อผิดพลาด (404, 500) |

---

## 2. รายละเอียดหน้าจอ (Detailed Screens)

### 2.1 Public Routes (บุคคลทั่วไป)
*   `/` หรือ `/home`: Landing Page
*   `/register`: หน้าลงทะเบียนผู้ใช้งานใหม่
*   `/events/register/:publicUrl`: หน้าลงทะเบียนเข้าร่วมงานอีเวนต์ (Public)
*   `/events/register/:publicUrl/confirm`: หน้ายืนยันอีเมลสำหรับการลงทะเบียน
*   `/verify/public/:templateId`: หน้าตรวจสอบข้อมูลสาธารณะ

### 2.2 Portal Routes (ระบบจัดการภายใน)
เข้าถึงได้ที่ `/portal/*` ต้องทำการ Login ก่อน

#### Authentication
*   `/portal/login`: หน้าเข้าสู่ระบบ
*   `/portal/mfa-setup`: ตั้งค่า Multi-Factor Authentication
*   `/portal/forgot-password`: แจ้งลืมรหัสผ่าน
*   `/portal/reset-password/:token`: ตั้งรหัสผ่านใหม่

#### Dashboard & Monitoring
*   `/portal/dashboard`: แดชบอร์ดหลัก
*   `/portal/company-dashboard`: แดชบอร์ดภาพรวมบริษัท
*   `/portal/monitoring`: หน้าจอ Monitor กล้องวงจรปิดแบบ Real-time
*   `/portal/hardware-status-dashboard`: สถานะฮาร์ดแวร์และเซิร์ฟเวอร์

#### Organization Management (จัดการองค์กร)
*   `/portal/employees`: จัดการข้อมูลพนักงาน
*   `/portal/departments`: จัดการแผนก
*   `/portal/positions`: จัดการตำแหน่งงาน
*   `/portal/structure`: ผังองค์กร (Org Chart)
*   `/portal/locations`: จัดการสถานที่ตั้ง
*   `/portal/company-documents`: เอกสารบริษัท
*   `/portal/announcements`: ประกาศข่าวสาร

#### Face Recognition & Biometrics (จดจำใบหน้า)
*   `/portal/watchlist`: จัดการรายชื่อเฝ้าระวัง (Watchlist)
*   `/portal/recognition-history`: ประวัติการตรวจจับใบหน้า
*   `/portal/biometric-data`: จัดการข้อมูล Biometric
*   `/portal/ai-models`: จัดการ AI Model
*   `/portal/face-recognition-live`: หน้าจอ Live View การจดจำใบหน้า

#### Access Control (ควบคุมการเข้าออก)
*   `/portal/access-dashboard`: แดชบอร์ดการเข้าออก
*   `/portal/access-control/doors`: จัดการประตูและจุดเข้าออก
*   `/portal/access-groups`: จัดการกลุ่มสิทธิ์การเข้าถึง
*   `/portal/access-schedules`: จัดการตารางเวลาเข้าออก
*   `/portal/access-logs`: ดูประวัติการเข้าออก
*   `/portal/qr-codes`: จัดการ QR Code
*   `/portal/rfid-cards`: จัดการบัตร RFID

#### Visitor Management (ผู้มาติดต่อ)
*   `/portal/visitor-dashboard`: แดชบอร์ดผู้มาติดต่อ
*   `/portal/visitors`: รายชื่อผู้มาติดต่อ
*   `/portal/visitor-invitations`: การเชิญผู้มาติดต่อล่วงหน้า
*   `/portal/visitor-badges`: จัดการบัตร Visitor
*   `/portal/visitor-blacklist`: รายชื่อ Blacklist

#### Vehicle & Parking (ยานพาหนะและที่จอดรถ)
*   `/portal/parking-dashboard`: แดชบอร์ดที่จอดรถ
*   `/portal/vehicles`: จัดการยานพาหนะ
*   `/portal/parking-spots`: จัดการช่องจอดรถ
*   `/portal/parking-reservation`: การจองที่จอดรถ
*   `/portal/parking-entry` / `exit`: ประวัติการเข้า-ออกลานจอด

#### Attendance (การลงเวลาทำงาน)
*   `/portal/attendance-dashboard`: แดชบอร์ดการลงเวลา
*   `/portal/attendance`: รายการลงเวลา
*   `/portal/timesheets`: จัดการ Timesheet
*   `/portal/leaves`: การลางาน
*   `/portal/config/shifts`: ตั้งค่ากะการทำงาน

#### Safety & Video Analytics (ความปลอดภัย)
*   `/portal/video-analytics`: การวิเคราะห์วิดีโอ
*   `/portal/heatmap-analytics`: แผนที่ความร้อน (Heatmap)
*   `/portal/safety-rules`: ตั้งค่ากฎความปลอดภัย
*   `/portal/ppe-detection`: ตรวจจับอุปกรณ์ PPE
*   `/portal/alerts`: จัดการการแจ้งเตือน
*   `/portal/incident-reports`: รายงานเหตุการณ์

### 2.3 Super Admin Routes (ผู้ดูแลระบบสูงสุด)
เข้าถึงได้ที่ `/super/*`

*   `/super/companies`: จัดการบริษัทในระบบ (Multi-tenant)
*   `/super/users`: จัดการผู้ใช้งานระบบระดับสูง
*   `/super/license`: จัดการ License และ Subscription
*   `/super/rbac`: จัดการ Roles และ Permissions ทั้งระบบ
*   `/super/audit-logs`: ดู Audit Logs ของทั้งระบบ
*   `/super/system-settings`: ตั้งค่าระบบ Global

### 2.4 Kiosk Routes
*   `/kiosk/:deviceId`: หน้าจอสำหรับรันบนเครื่อง Kiosk (เช่น จุดลงทะเบียนหน้างาน)

---

## 3. การเชื่อมต่อ API (API Integration)

Frontend เชื่อมต่อกับ Backend ผ่าน `ApiService` (`src/app/core/services/api.service.ts`)
*   **Base URL:** `http://localhost:8080/api/v1` (Dev) หรือ `https://ivap.tech/api/v1` (Prod)
*   **Authentication:** แนบ Bearer Token ใน Header โดยอัตโนมัติ
*   **Data Transformation:** มีระบบแปลง field จาก `snake_case` (Backend) เป็น `camelCase` (Frontend) อัตโนมัติ

### Services หลัก
*   `AuthService`: จัดการ Login/Logout/Token
*   `CompanyService`: ข้อมูลบริษัท
*   `EmployeeService`: ข้อมูลพนักงาน
*   `FaceService`: ข้อมูลใบหน้าและ Biometrics
*   `AccessControlService`: ข้อมูลประตูและสิทธิ์
*   `VideoAnalyticsService`: ข้อมูลกล้องและการวิเคราะห์
*   `TenantConfigService`: จัดการการโหลด Config และ Theme ของแต่ละ Tenant (New)

### Multi-Tenant Features (New)
*   **Dynamic Theming:** ระบบจะโหลดสี Theme และ Logo ตาม Tenant Config ที่ได้รับจาก API (`APP_INITIALIZER`)
*   **Tenant Config:** เก็บข้อมูล `tenantId`, `primaryColor`, `logoUrl` ไว้ใน `TenantConfigService`
