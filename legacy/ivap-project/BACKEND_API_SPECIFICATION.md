# รายละเอียด Backend API Specification (IVAP_SERVICE)

เอกสารนี้รวบรวมรายละเอียดของ API Endpoints, Data Models และข้อกำหนดทางเทคนิคของ `IVAP_SERVICE` ซึ่งพัฒนาด้วย FastAPI

## 1. ข้อมูลทางเทคนิค (Technical Spec)

*   **Framework:** FastAPI (Python 3.11+)
*   **Database:** PostgreSQL (Async SQLAlchemy) + **pgvector**
*   **API Prefix:** `/api/v1`
*   **Documentation:** `/docs` (Swagger UI), `/redoc`

## 2. กลุ่ม API (API Groups)

### 2.1 Authentication & Authorization (`/auth`, `/mfa`)
*   `POST /auth/login`: เข้าสู่ระบบ (รับ Username/Password คืน JWT)
*   `POST /auth/register`: สมัครสมาชิกใหม่
*   `POST /auth/refresh`: ขอ Token ใหม่
*   `POST /mfa/*`: จัดการ Multi-Factor Authentication (Setup, Verify)

### 2.2 Organization (`/companies`, `/departments`, `/positions`)
*   `GET/POST /companies`: CRUD ข้อมูลบริษัท
*   `GET/POST /sites`: จัดการ Site/Location
*   `GET/POST /employees`: จัดการข้อมูลพนักงาน
*   `GET /structure`: ดึงโครงสร้างองค์กรแบบ Tree

### 2.3 Face Recognition (`/face`, `/biometric-data`)
*   `POST /face/members/{id}/add-face`: เพิ่มใบหน้าให้สมาชิก (InsightFace 512-d embedding)
*   `POST /face/verify/{id}`: ตรวจสอบใบหน้า (1:1 Verification)
*   `POST /face/recognize-many`: ค้นหาใบหน้าจากรูปภาพ (1:N Identification)
*   `GET /biometric-data`: ดึงข้อมูล Biometric ของผู้ใช้

### 2.4 Access Control (`/doors`, `/access-control`)
*   `GET/POST /doors`: จัดการประตูและ Controller
*   `GET/POST /access-groups`: จัดการกลุ่มสิทธิ์การเข้าถึง
*   `GET /access-logs`: ดูประวัติการเข้าออก
*   `GET/POST /qr-codes`: สร้างและตรวจสอบ QR Code
*   `GET/POST /rfid-cards`: จัดการบัตร RFID

### 2.5 Visitor Management (`/visitors`, `/guests`)
*   `POST /visitors/check-in`: เช็คอินผู้มาติดต่อ
*   `POST /visitors/check-out`: เช็คเอาท์
*   `POST /visitors/invite`: ส่งคำเชิญทางอีเมล
*   `GET /visitor-blacklist`: ตรวจสอบรายชื่อห้ามเข้า

### 2.6 Vehicle & Parking (`/vehicles`, `/parking`)
*   `GET/POST /vehicles`: ลงทะเบียนยานพาหนะ
*   `GET/POST /parking/spaces`: จัดการช่องจอดรถ
*   `POST /parking/entry` / `exit`: บันทึกการเข้าออกลานจอด
*   `GET /parking/statistics`: ดูสถิติการใช้งานที่จอดรถ

### 2.7 Video Analytics & AI (`/video-analytics`, `/ai-models`)
*   `GET/POST /video-analytics/cameras`: จัดการกล้อง (RTSP URL)
*   `POST /video-analytics/analyze-video`: ส่งวิดีโอไปวิเคราะห์
*   `POST /ai-models/ppe/detect`: ตรวจจับ PPE (หมวก, เสื้อ)
*   `GET /alerts`: ดึงข้อมูลการแจ้งเตือนความปลอดภัย

### 2.8 Media Server (`/media-server`)
*   `POST /streams/start`: เริ่มต้น Stream (HLS/WebRTC)
*   `GET /streams/{id}/status`: ดูสถานะ Stream

### 2.9 System & Monitoring (`/system`, `/monitoring`)
*   `GET /health`: ตรวจสอบสถานะระบบ (Health Check)
*   `GET /metrics`: Prometheus Metrics
*   `GET /hardware`: สถานะ CPU/RAM/Disk ของ Server
*   `GET /tenant/config`: ดึงการตั้งค่าของ Tenant (Logo, Theme)

## 3. Data Models หลัก (Key Models)

### Core
*   **Company:** ข้อมูลบริษัทแม่
*   **Member:** ผู้ใช้งานระบบ (Login Account)
*   **Employee:** ข้อมูลพนักงาน (Profile, Department)

### Biometrics
*   **FaceEncoding:** เก็บ Vector ใบหน้า (Array of float, 512 dimensions)
    *   *Update:* ใช้ `pgvector` type `vector(512)`
    *   *Update:* มีการทำ **Partitioning** ตาม `tenant_id`
*   **BiometricData:** ข้อมูลภาพใบหน้าต้นฉบับ (Path)

### Access Control
*   **Door:** จุดเข้าออก
*   **AccessLog:** บันทึกการผ่านเข้าออก (Who, Where, When, Result)

### Safety & Analytics
*   **SafetyRule:** กฎความปลอดภัย (Condition Logic, Action Plan)
*   **SafetyIncident:** เหตุการณ์ความปลอดภัยที่ตรวจจับได้
*   **VideoAlert:** การแจ้งเตือนจากกล้อง

### Metering & Billing (New)
*   **MeteringEvent:** บันทึกเหตุการณ์การใช้งาน (API Call, Face Match)
    *   Fields: `tenant_id`, `event_type`, `quantity`, `timestamp`

## 4. กฎการพัฒนา (Development Rules)

อ้างอิงจาก `BACKEND_API_RULES.md`:

1.  **Face Recognition:**
    *   ใช้ **InsightFace** เท่านั้น
    *   Embeddings ต้องเป็น **512-d** และ **L2 Normalized**
    *   Threshold มาตรฐานคือ **1.24**

2.  **Real-time:**
    *   ใช้ **Redis Pub/Sub** สำหรับสื่อสารระหว่าง Process
    *   Topics: `video_frame`, `alert`, `face_detection`

3.  **Database & Multi-Tenancy:**
    *   ใช้ **SQLAlchemy AsyncIO**
    *   **Row-Level Security (RLS):** เปิดใช้งานบนตารางสำคัญ (`FaceEncoding`, `Visitor`, etc.)
    *   **Tenant Context:** ต้องส่ง `X-Tenant-ID` header มากับทุก Request เพื่อให้ `TenantMiddleware` ทำงาน

4.  **Error Handling:**
    *   ห้าม raise HTTPException เอง ให้ใช้ module `error_handler`

5.  **Webhooks:**
    *   ใช้ `WebhookService` ในการส่งข้อมูลออกไปยัง External System
    *   ระบบมี Retry Logic (Exponential Backoff) อัตโนมัติ
