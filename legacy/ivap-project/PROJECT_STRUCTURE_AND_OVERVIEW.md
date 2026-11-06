# รายงานการออกแบบสถาปัตยกรรมระบบขั้นสูง: IVAP (Intelligent Video Analytics Platform)
## เว็บแอปพลิเคชันบริหารจัดการ AI เพื่อความปลอดภัยภาคอุตสาหกรรมและเมืองอัจฉริยะ

เอกสารฉบับนี้รวบรวมข้อมูลโครงสร้างของโปรเจ็ค สถาปัตยกรรมระบบขั้นสูง และกลยุทธ์ทางเทคโนโลยี สำหรับระบบ IVAP ทั้งในส่วนของ Frontend (Angular) และ Backend (FastAPI Service)

---

## 1. บทนำและบริบททางยุทธศาสตร์ (Introduction and Strategic Context)

ในยุคปัจจุบันที่เทคโนโลยีปัญญาประดิษฐ์ (Artificial Intelligence - AI) และอินเทอร์เน็ตของสรรพสิ่ง (Internet of Things - IoT) ได้เข้ามามีบทบาทสำคัญในการเปลี่ยนแปลงโครงสร้างพื้นฐานของเมืองและภาคอุตสาหกรรม การพัฒนาระบบบริหารจัดการที่มีประสิทธิภาพ แม่นยำ และตอบสนองต่อเหตุการณ์ได้ทันท่วงที (Real-time Responsiveness) จึงเป็นความท้าทายหลักของการออกแบบระบบ

**IVAP** ถูกออกแบบมาเพื่อเป็นโซลูชันที่ครอบคลุมสำหรับระบบบริหารจัดการและแสดงผล AI ด้านความปลอดภัย รองรับทั้ง **Industrial Safety** (ความปลอดภัยในโรงงาน) และ **Smart City Management** (การบริหารจัดการเมืองอัจฉริยะ)

ความต้องการของระบบที่ซับซ้อนนี้ครอบคลุมตั้งแต่:
*   การรับส่งข้อมูลภาพวิดีโอความละเอียดสูง (High-Resolution Video Streaming)
*   การประมวลผลข้อมูลจากเซ็นเซอร์นับล้านจุด (Massive IoT Sensor Processing)
*   การจัดการโมเดล AI ที่หลากหลาย (Multi-Model AI Registry)
*   การแสดงผลข้อมูลเชิงลึกผ่านแดชบอร์ดที่มีความซับซ้อนสูง (Advanced Operations Dashboard)

สถาปัตยกรรมนี้จึงเน้นการ **บูรณาการเชิงลึก (Deep Integration)** ระหว่างความเร็วในการประมวลผลของ **Python Ecosystem (FastAPI)** และความแข็งแกร่งของโครงสร้างแอปพลิเคชันระดับองค์กรของ **Angular Enterprise Platform**

---

## 2. สถาปัตยกรรมระบบและกลยุทธ์ทางเทคโนโลยี (System Architecture Strategy)

ระบบใช้สถาปัตยกรรมแบบ **Modern Monolith** (หรือ Microservices ตามขนาดการติดตั้ง) โดยเน้น **Separation of Concerns** ระหว่างการจัดการข้อมูล, การประมวลผลทางธุรกิจ, และการแสดงผล

### 2.1 โครงสร้างระบบฝั่ง Backend: FastAPI High-Performance Framework (`IVAP_SERVICE`)
FastAPI ได้รับการคัดเลือกเป็นแกนหลักเนื่องด้วยคุณสมบัติที่โดดเด่น:

*   **Asynchronous & Non-blocking I/O:** ทำงานบนมาตรฐาน **ASGI** รองรับ High-concurrency Workloads สำหรับจัดการ WebSockets จำนวนมหาศาล (Event Alerts & Telemetry) โดยไม่ต้อง Polling
*   **Data Validation with Pydantic:** ใช้ Python Type Hints ในการตรวจสอบความถูกต้องของข้อมูล (Schema Validation) ตั้งแต่ขาเข้า ลดความผิดพลาดของ Runtime Errors และเพิ่มความปลอดภัยของข้อมูล
*   **Dependency Injection (DI):** ระบบ DI ที่ทรงพลังช่วยจัดการ Database Sessions, Authentication Scope, และ External Services อย่างเป็นระบบ ง่ายต่อการทดสอบ (Mocking & Unit Testing)

**โครงสร้างโฟลเดอร์ (Backend):**
```
IVAP_SERVICE/
├── src/
│   ├── main.py                    # Application Entry Point
│   ├── config/                    # Settings & Environment Config
│   ├── models/                    # Database Models (SQLAlchemy)
│   ├── schemas/                   # Pydantic Models (DTOs)
│   ├── repositories/              # Data Access Layer
│   ├── services/                  # Business Logic & AI Orchestration
│   ├── controllers/               # API Route Handlers
│   ├── auth/                      # OAuth2 & RBAC Logic
│   └── middlewares/               # Custom Interceptors
```

### 2.2 โครงสร้างระบบฝั่ง Frontend: Angular Enterprise Platform (`IVAP_WEB`)
Angular 20+ ถูกเลือกใช้เพื่อสร้าง UI ที่มีความซับซ้อนและเสถียรสำหรับ Enterprise:

*   **Standalone Components:** ลดความซับซ้อนของ NgModule เน้นความยืดหยุ่นและการทำ Lazy Loading
*   **Signals & Fine-grained Reactivity:** ใช้ระบบ Signals เพื่อการจัดการ State ที่มีประสิทธิภาพสูงสุด ลด Change Detection Cycles ที่ไม่จำเป็น เหมาะสำหรับ Real-time Dashboard
*   **TypeScript Integration:** ใช้ TypeScript อย่างเคร่งครัดเพื่อรักษา Data Contracts ให้ตรงกับ Backend API models (Pydantic) เสมอ

**โครงสร้างโฟลเดอร์ (Frontend):**
```
IVAP_WEB/
├── src/
│   ├── app/
│   │   ├── core/                    # Singleton Services, Models, Guards
│   │   ├── features/                # Feature Modules (Portal, Auth, Admin)
│   │   │   ├── portal/              # Dashboard & Operational UI
│   │   │   ├── face-recognition/    # Enrollment & Biometric Mgmt
│   │   │   └── smart-surveillance/  # Rule Builder & Analytics
│   │   └── shared/                  # Reusable Components (UI Kit)
```

---

## 3. การออกแบบโมเดลข้อมูล (Comprehensive Data Modeling)

โครงสร้างข้อมูลถูกออกแบบให้รองรับ Multi-tenancy และมีความยืดหยุ่นสูง

### 3.1 องค์กรและการยืนยันตัวตน (Organization & Identity)
*   **Organization:** Root entity เก็บ Global Config (`JSONB`) รองรับ SaaS
*   **Site:** พื้นที่ทางกายภาพ (โรงงาน/เมือง) รองรับพิกัด GIS และ Floor Plan
*   **User & Role:** ใช้ RBAC (Role-Based Access Control) ที่ละเอียด (Permission Scopes)

### 3.2 สินทรัพย์และอุปกรณ์ (Asset & Device)
*   **CameraAsset:** เก็บ RTSP URL (Main/Sub), รุ่น, เฟิร์มแวร์
*   **IoTSensor:** รองรับ Protocol หลากหลาย (MQTT, Modbus) ผ่าน JSONB config
*   **FleetVehicle:** เชื่อมโยงข้อมูลยานพาหนะกับระบบความปลอดภัย

### 3.3 AI Configuration & Safety Rules
*   **AIModelRegistry:** ทะเบียนคุมโมเดล AI (Version Control) รองรับ Docker Images
*   **AnalyticsConfig:** การตั้งค่า Per-camera (ROI Polygons, Line Crossings)
*   **SafetyRule:** Rule Engine เงื่อนไขซับซ้อน (`AND`, `OR` logic) และ Automated Actions

### 3.4 เหตุการณ์และการรายงาน (Incident & Reporting)
*   **SafetyIncident:** ตารางหลักเก็บเหตุการณ์ Snapshot, Video Clip, และ Metadata
*   **TrafficMetric:** ข้อมูล Time-series สำหรับสถิติจราจร
*   **IncidentAuditLog:** ตรวจสอบย้อนกลับการดำเนินการ (Audit Trail)

---

## 4. รายละเอียดหน้าจอ User Interface (UI Specifications)

### 4.1 Executive Dashboard
*   **Safety Scorecard:** Gauge Chart แสดงดัชนีความปลอดภัย
*   **Live Ticker:** ข่าวด่วนเหตุการณ์ล่าสุด
*   **Map Visualization:** Interactive GIS Map แสดงสถานะ Site ตามสี (Red/Yellow/Green)

### 4.2 Operation Center (Video Wall)
*   **Grid Layout System:** Drag & Drop กล้อง (Gridstack)
*   **Real-time AI Overlay:** วาด Bounding Boxes/Skeleton บน Canvas Layer ทับวิดีโอ (Sync ผ่าน WebSocket)
*   **Alert Side Panel:** รายการแจ้งเตือน Real-time พร้อม Quick Actions

### 4.3 Incident Management
*   **Evidence Player:** Video Player พร้อม Frame-stepping, Zoom, Speed control
*   **Investigation Form:** บันทึก Root Cause และ Corrective Actions

### 4.4 Advanced Analytics & Rule Builder
*   **Interactive Canvas Editor:** วาด ROI, Tripwires บนภาพจริง
*   **Heatmap Report:** แผนที่ความร้อนแสดงความหนาแน่นของผู้คน/รถ
*   **Export Center:** สร้างรายงาน PDF/Excel อัตโนมัติ (Automated Reporting)

---

## 5. การบูรณาการและการไหลของข้อมูล (System Integration & Data Flow)

### 5.1 Authentication Flow
ใข้ **OAuth2 with Password Flow + JWT**:
1.  Login -> รับ Access Token
2.  Angular `HttpInterceptor` แนบ Token ใน Header
3.  Token Storage ใน Secure Storage (HttpOnly Cookie / Memory)

### 5.2 Real-time Data (WebSockets)
1.  **Connection:** `ws://api/v1/stream` + Auth Token
2.  **Pub/Sub:** Backend ใช้ Redis Pub/Sub กระจาย Event จาก AI Workers -> API Instances -> WebSocket Clients
3.  **Reconnection:** Angular Service มี Logic Auto-reconnect (Exponential Backoff)

### 5.3 Video Streaming Infrastructure
*   **Source:** RTSP from CCTV
*   **Transcoding:** Media Server แปลงเป็น **HLS** (Playback) หรือ **WebRTC** (Live/Low Latency)
*   **Component:** Angular `StreamSelectorComponent` เลือก Stream Type อัตโนมัติ

---

## 6. แนวทางการปฏิบัติงานและการขยายระบบ (Operational Excellence)

*   **MLOps:** Model Registry รองรับการทำ A/B Testing และ Rollback โมเดลโดยไม่ต้องแก้โค้ด
*   **Observability:** OpenTelemetry Tracing + Structured Logging (JSON)
*   **Scalability:** Container-based Deployment (Docker/K8s), แยก Read/Write Database Replica, ใช้ Partitioning สำหรับ Table ขนาดใหญ่

---

**สรุป:** สถาปัตยกรรมนี้ผสมผสานความเร็วของ FastAPI, ความเสถียรของ Angular Enterprise, และโครงสร้างข้อมูลที่ยืดหยุ่น เพื่อสร้างแพลตฟอร์มความปลอดภัยที่ทันสมัย รองรับการขยายตัว และพร้อมสำหรับอนาคต (Future-proof)
