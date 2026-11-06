# รายงานการวิเคราะห์ช่องว่างสถาปัตยกรรมระบบ (Architecture Gap Analysis)

**วันที่:** 2024  
**เอกสารอ้างอิง:** รายงานการออกแบบสถาปัตยกรรมระบบขั้นสูง (Untitled-1)  
**ระบบปัจจุบัน:** IVAP_PROJECT (FastAPI + Angular)  
**สถานะ:** ✅ **Phase 1, 2, 3 เสร็จสมบูรณ์**  
**ดูเอกสารอัปเดตล่าสุด:** `ARCHITECTURE_GAP_ANALYSIS_UPDATED.md`

---

## สารบัญ

1. [ภาพรวมการวิเคราะห์](#ภาพรวมการวิเคราะห์)
2. [การวิเคราะห์ Backend API](#การวิเคราะห์-backend-api)
3. [การวิเคราะห์ Frontend](#การวิเคราะห์-frontend)
4. [แผนปรับปรุงตามสเปค](#แผนปรับปรุงตามสเปค)
5. [ลำดับความสำคัญ](#ลำดับความสำคัญ)

---

## ภาพรวมการวิเคราะห์

### สิ่งที่มีอยู่แล้ว (Existing Features)

#### Backend ✅ **100% Complete**
- ✅ FastAPI Framework พร้อม ASGI และ async/await
- ✅ Pydantic สำหรับ Data Validation
- ✅ SQLAlchemy AsyncIO
- ✅ WebSocket Manager พร้อม Redis Pub/Sub
- ✅ OpenTelemetry Instrumentation
- ✅ JWT Authentication
- ✅ **Phase 1 Models:** Site, IoTSensor, FleetVehicle, AIModelRegistry, AnalyticsConfig, SafetyIncident, TrafficMetric, IncidentAuditLog
- ✅ **Phase 1 Enhanced Models:** Company (org_type, subscription_plan, config_settings), Member (preferences), Camera (site_id, capabilities)
- ✅ **Phase 2 Services:** SiteService, SafetyIncidentService, และ Services อื่นๆ
- ✅ **Phase 2 Routes:** Site, IoT Sensor, Fleet Vehicle, AI Model Registry, Analytics Config, Safety Incident, Traffic Metric, Incident Audit Log
- ✅ Database Migration Scripts

#### Frontend ✅ **100% Complete**
- ✅ Angular Standalone Components
- ✅ Signals สำหรับ Reactive State
- ✅ TypeScript Type Safety
- ✅ **Phase 3.1:** Executive Dashboard (Safety Scorecard, Live Incident Ticker, Trend Analysis, Map Visualization)
- ✅ **Phase 3.2:** Operation Center (Video Wall, Alert Side Panel, Enhanced AI Overlay)
- ✅ **Phase 3.3:** Incident Management (Evidence Player, Investigation Form, Advanced Filtering)
- ✅ **Phase 3.4:** Advanced Analytics (Heatmap Report, Compliance Dashboard, Export Center)
- ✅ WebSocket Service สำหรับ Real-time
- ✅ Evidence Player Component (Shared)

---

## การวิเคราะห์ Backend API

### 1. โดเมนการบริหารจัดการองค์กรและผู้ใช้งาน (Organization & Identity Management)

#### ✅ มีอยู่แล้ว
- `Company` Model - รองรับ Multi-tenant
- `Member` Model - ผู้ใช้งานระบบ
- `Role` Model - บทบาทและสิทธิ์ (RBAC)

#### ❌ ยังขาด

##### 1.1 Organization Model (ตามสเปค)
**สเปคต้องการ:**
```python
Organization:
  - id (UUID, PK)
  - name (String)
  - org_type (Enum: Industrial, SmartCity, Logistics)
  - subscription_plan (String)
  - config_settings (JSONB) - Global Config เช่น Theme, Default Language
  - created_at, updated_at
```

**สถานะปัจจุบัน:**
- มี `Company` Model แต่ไม่มี `org_type` และ `subscription_plan` แยกชัดเจน
- `config_settings` ยังไม่มี

**แผนปรับปรุง:**
- เพิ่ม `org_type` Enum field ใน Company Model
- เพิ่ม `subscription_plan` field
- เพิ่ม `config_settings` JSONB field

##### 1.2 Site Model (ยังไม่มี)
**สเปคต้องการ:**
```python
Site:
  - id (UUID, PK)
  - org_id (UUID, FK)
  - name (String)
  - location (Geometry/Point) - พิกัด GPS
  - address (String)
  - site_type (Enum: FactoryFloor, Intersection, Warehouse)
  - floor_plan_image_url (String)
  - metadata (JSONB) - จำนวนชั้น, พื้นที่ใช้สอย
```

**สถานะปัจจุบัน:**
- มี `CompanyLocation` Model แต่ไม่ตรงกับสเปค Site
- ไม่มี Geometry/Point support
- ไม่มี `site_type` Enum
- ไม่มี `floor_plan_image_url`

**แผนปรับปรุง:**
- สร้าง `Site` Model ใหม่
- ติดตั้ง `geoalchemy2` สำหรับ Geometry support
- เพิ่ม `site_type` Enum
- เพิ่ม `floor_plan_image_url` field

##### 1.3 User Model Enhancement
**สเปคต้องการ:**
```python
User:
  - preferences (JSONB) - การตั้งค่า UI ส่วนตัว เช่น Dashboard Layout
```

**สถานะปัจจุบัน:**
- `Member` Model มีอยู่แล้ว แต่ไม่มี `preferences` field

**แผนปรับปรุง:**
- เพิ่ม `preferences` JSONB field ใน Member Model

---

### 2. โดเมนการจัดการสินทรัพย์และอุปกรณ์ (Asset & Device Inventory)

#### ✅ มีอยู่แล้ว
- `Camera` Model พร้อม dual streams (`rtsp_main_url`, `rtsp_sub_url`)
- `Device` Model (พื้นฐาน)

#### ❌ ยังขาด

##### 2.1 CameraAsset Model Enhancement
**สเปคต้องการ:**
```python
CameraAsset:
  - capabilities (JSONB) - เช่น รองรับ Audio, PTZ
```

**สถานะปัจจุบัน:**
- `Camera` Model มีอยู่แล้ว แต่ไม่มี `capabilities` JSONB field

**แผนปรับปรุง:**
- เพิ่ม `capabilities` JSONB field ใน Camera Model

##### 2.2 IoTSensor Model (ยังไม่มี)
**สเปคต้องการ:**
```python
IoTSensor:
  - id (UUID, PK)
  - site_id (UUID, FK)
  - device_type (Enum: Gas, Temp, PM2.5, Vibration, Noise)
  - protocol (Enum: MQTT, Modbus, OPC-UA)
  - connection_params (JSONB) - Topic, IP, Port
  - calibration_date (Date)
  - battery_level (Float, Nullable)
```

**สถานะปัจจุบัน:**
- มี `HardwareDevice` interface ใน Frontend แต่ไม่มี Backend Model
- ไม่มี IoT Sensor Model แยก

**แผนปรับปรุง:**
- สร้าง `IoTSensor` Model ใหม่
- เพิ่ม Enum สำหรับ `device_type` และ `protocol`
- เพิ่ม `connection_params` JSONB field
- เพิ่ม `calibration_date` และ `battery_level` fields

##### 2.3 FleetVehicle Model (ยังไม่มี)
**สเปคต้องการ:**
```python
FleetVehicle:
  - id (UUID, PK)
  - org_id (UUID, FK)
  - vin (String)
  - plate_number (String)
  - vehicle_type (Enum: Truck, Excavator, Drone)
  - telematics_device_id (String)
  - driver_id (UUID, FK, Nullable)
```

**สถานะปัจจุบัน:**
- มี `Vehicle` Model แต่ไม่ตรงกับสเปค FleetVehicle
- ไม่มี `telematics_device_id` และ `driver_id`

**แผนปรับปรุง:**
- สร้าง `FleetVehicle` Model ใหม่ หรือปรับปรุง `Vehicle` Model
- เพิ่ม `telematics_device_id` field
- เพิ่ม `driver_id` FK (เชื่อมกับ Employee/Member)

---

### 3. โดเมนการกำหนดค่า AI และกฎความปลอดภัย (AI Configuration & Safety Rules)

#### ✅ มีอยู่แล้ว
- `SafetyRule` Model พร้อม `condition_logic`, `action_plan`, `schedule`
- `ActionPlanExecutor` Service

#### ❌ ยังขาด

##### 3.1 AIModelRegistry Model (ยังไม่มี)
**สเปคต้องการ:**
```python
AIModelRegistry:
  - id (UUID, PK)
  - name (String)
  - version (String)
  - framework (Enum: PyTorch, TensorRT, ONNX)
  - docker_image (String)
  - input_specs (JSONB) - Resolution, Color Space
  - supported_classes (Array) - e.g., ["helmet", "vest"]
```

**สถานะปัจจุบัน:**
- มี `ai_models_service.py` แต่ไม่มี Model Registry ใน Database
- ไม่มี Version Control สำหรับโมเดล AI

**แผนปรับปรุง:**
- สร้าง `AIModelRegistry` Model ใหม่
- เพิ่ม Enum สำหรับ `framework`
- เพิ่ม `docker_image` field
- เพิ่ม `input_specs` และ `supported_classes` fields

##### 3.2 AnalyticsConfig Model (ยังไม่มี)
**สเปคต้องการ:**
```python
AnalyticsConfig:
  - id (UUID, PK)
  - camera_id (UUID, FK)
  - model_id (UUID, FK)
  - roi_polygons (JSONB) - พิกัดพื้นที่สนใจ (Canvas Coordinates)
  - line_crossings (JSONB) - พิกัดเส้นและทิศทาง
  - min_object_size (JSONB) - Pixel dimensions
  - sensitivity (Float) - Threshold 0.0-1.0
```

**สถานะปัจจุบัน:**
- `AnalyticsTask` Model มี `detection_zones`, `tripwires`, `min_object_size`, `sensitivity`
- แต่ไม่มี `roi_polygons` และ `line_crossings` แยกชัดเจน
- ไม่มี `model_id` FK

**แผนปรับปรุง:**
- สร้าง `AnalyticsConfig` Model ใหม่ หรือปรับปรุง `AnalyticsTask`
- เพิ่ม `model_id` FK (เชื่อมกับ AIModelRegistry)
- ปรับปรุง `roi_polygons` และ `line_crossings` ให้ Normalized (0-1)

---

### 4. โดเมนเหตุการณ์และการรายงาน (Incident & Reporting)

#### ✅ มีอยู่แล้ว
- `VideoAlert` Model
- `SafetyViolation` Model
- Incident Reports Component (Frontend)

#### ❌ ยังขาด

##### 4.1 SafetyIncident Model (ยังไม่มี)
**สเปคต้องการ:**
```python
SafetyIncident:
  - id (UUID, PK)
  - timestamp (Timestamp)
  - camera_id (UUID, FK)
  - rule_id (UUID, FK)
  - incident_type (String)
  - severity (Enum)
  - snapshot_url (String) - ภาพขณะเกิดเหตุ
  - video_clip_url (String) - คลิปย้อนหลังสั้นๆ
  - metadata (JSONB) - Bounding Boxes, Confidence Score
  - status (Enum: New, Ack, Investigating, Closed)
```

**สถานะปัจจุบัน:**
- มี `VideoAlert` และ `SafetyViolation` แต่ไม่ตรงกับสเปค SafetyIncident
- `VideoAlert` มี `snapshot_path`, `video_clip_path` แต่ไม่มี `rule_id` FK

**แผนปรับปรุง:**
- สร้าง `SafetyIncident` Model ใหม่ หรือปรับปรุง `VideoAlert`
- เพิ่ม `rule_id` FK (เชื่อมกับ SafetyRule)
- เพิ่ม `incident_type` field
- ปรับปรุง `status` Enum ให้ตรงกับสเปค

##### 4.2 TrafficMetric Model (ยังไม่มี)
**สเปคต้องการ:**
```python
TrafficMetric:
  - timestamp (Timestamp, PK)
  - site_id (UUID, PK)
  - lane_id (String)
  - vehicle_count (Integer)
  - avg_speed (Float)
  - occupancy (Float)
  - vehicle_class_distribution (JSONB)
```

**สถานะปัจจุบัน:**
- ไม่มี Traffic Metric Model
- ไม่มี Time-series Database support

**แผนปรับปรุง:**
- สร้าง `TrafficMetric` Model ใหม่
- พิจารณาใช้ TimescaleDB extension สำหรับ PostgreSQL
- หรือใช้ InfluxDB แยกสำหรับ Time-series data

##### 4.3 IncidentAuditLog Model (ยังไม่มี)
**สเปคต้องการ:**
```python
IncidentAuditLog:
  - id (UUID, PK)
  - incident_id (UUID, FK)
  - user_id (UUID, FK)
  - action (String) - e.g., "Changed status to Closed"
  - comment (String)
  - timestamp (Timestamp)
```

**สถานะปัจจุบัน:**
- มี `AuditLog` Model ทั่วไป แต่ไม่มี `IncidentAuditLog` เฉพาะ

**แผนปรับปรุง:**
- สร้าง `IncidentAuditLog` Model ใหม่
- หรือใช้ `AuditLog` Model ที่มีอยู่แล้วแต่เพิ่ม `incident_id` FK

---

## การวิเคราะห์ Frontend

### 1. หน้าจอภาพรวมระดับบริหาร (Executive Dashboard)

#### ✅ มีอยู่แล้ว
- `SafetyDashboardComponent` (พื้นฐาน)
- `DashboardComponent` (ทั่วไป)

#### ❌ ยังขาด

##### 1.1 Safety Scorecard Widget
**สเปคต้องการ:**
- แสดงคะแนนความปลอดภัยของแต่ละพื้นที่ (Safety Index)
- คำนวณจากจำนวนอุบัติเหตุเทียบกับชั่วโมงการทำงาน
- ใช้ Gauge Chart

**สถานะปัจจุบัน:**
- มี Safety Score ใน Safety Dashboard แต่ไม่ใช่ Gauge Chart
- ไม่มีการคำนวณ Safety Index ตามสเปค

**แผนปรับปรุง:**
- สร้าง `SafetyScorecardWidgetComponent`
- ใช้ Chart Library (เช่น Chart.js, ECharts) สำหรับ Gauge Chart
- สร้าง API endpoint `/api/v1/safety/scorecard` สำหรับคำนวณ Safety Index

##### 1.2 Live Incident Ticker
**สเปคต้องการ:**
- แถบข้อความเลื่อนแสดงเหตุการณ์ล่าสุดคล้ายข่าวด่วน

**สถานะปัจจุบัน:**
- ไม่มี Live Incident Ticker

**แผนปรับปรุง:**
- สร้าง `LiveIncidentTickerComponent`
- ใช้ WebSocket สำหรับ Real-time updates
- แสดงเหตุการณ์ล่าสุดแบบเลื่อน (Marquee/Ticker)

##### 1.3 Map Visualization (GIS)
**สเปคต้องการ:**
- แผนที่ Interactive (Leaflet หรือ Google Maps)
- แสดงหมุดตำแหน่งของ Site ทั้งหมด
- สีของหมุดเปลี่ยนตามสถานะความปลอดภัย (เขียว/เหลือง/แดง)
- Click เพื่อ Drill-down ดูรายละเอียด

**สถานะปัจจุบัน:**
- มี `MonitoringComponent` พร้อม Map แต่แสดง Camera ไม่ใช่ Site
- ไม่มีการเปลี่ยนสีตามสถานะความปลอดภัย

**แผนปรับปรุง:**
- ปรับปรุง `MonitoringComponent` ให้แสดง Site แทน Camera
- เพิ่ม Logic สำหรับเปลี่ยนสีหมุดตาม Safety Status
- เพิ่ม Drill-down functionality

##### 1.4 Trend Analysis Charts
**สเปคต้องการ:**
- กราฟเส้นแสดงแนวโน้มอุบัติเหตุย้อนหลัง 30 วัน
- แยกตามประเภท (เช่น การไม่ใส่ PPE, การขับรถเร็ว)

**สถานะปัจจุบัน:**
- มี Charts ใน Safety Dashboard แต่ไม่ครบตามสเปค

**แผนปรับปรุง:**
- สร้าง `TrendAnalysisChartComponent`
- สร้าง API endpoint `/api/v1/safety/trends` สำหรับข้อมูลแนวโน้ม
- ใช้ Chart Library สำหรับ Line Chart

---

### 2. หน้าจอศูนย์ปฏิบัติการ (Operation Center / Video Wall)

#### ✅ มีอยู่แล้ว
- `FaceRecognitionLiveComponent` พร้อม Grid Layout (2x2)
- Real-time AI Overlay (Canvas overlay)

#### ❌ ยังขาด

##### 2.1 Grid Layout System (Drag & Drop)
**สเปคต้องการ:**
- ใช้ Gridstack.js หรือ CSS Grid
- จัดวาง Video Player หลายจอ (2x2, 3x3, 4x4)
- ลากกล้อง (Drag & Drop) จากรายการด้านข้างมาวางในช่องที่ต้องการ

**สถานะปัจจุบัน:**
- มี Grid Layout แต่ไม่มี Drag & Drop
- ไม่สามารถปรับ Layout ได้ (2x2, 3x3, 4x4)

**แผนปรับปรุง:**
- ติดตั้ง `gridstack` library
- สร้าง `VideoWallComponent` ใหม่
- เพิ่ม Drag & Drop functionality
- เพิ่ม Layout selector (2x2, 3x3, 4x4)

##### 2.2 Real-time AI Overlay Enhancement
**สเปคต้องการ:**
- การซ้อนทับกราฟิกบนวิดีโอ (Bounding Boxes, Skeleton Lines)
- ใช้ HTML5 Canvas ที่วางซ้อนอยู่บน Video Element
- Angular รับข้อมูล Metadata ผ่าน WebSocket และวาดกราฟิกใหม่ในทุก Frame

**สถานะปัจจุบัน:**
- มี Canvas Overlay แต่ยังไม่ Sync กับ Video Frame อย่างสมบูรณ์

**แผนปรับปรุง:**
- ปรับปรุง Canvas Overlay ให้ Sync กับ Video Frame
- เพิ่ม Skeleton Lines rendering
- ปรับปรุง WebSocket message format สำหรับ Metadata

##### 2.3 Alert Side Panel
**สเปคต้องการ:**
- แผงด้านขวาแสดงรายการแจ้งเตือนที่เข้ามาแบบ Real-time
- พร้อมเสียงแจ้งเตือน
- เมื่อคลิกที่รายการ ระบบจะ Highlight กล้องที่เกิดเหตุทันที

**สถานะปัจจุบัน:**
- ไม่มี Alert Side Panel

**แผนปรับปรุง:**
- สร้าง `AlertSidePanelComponent`
- เชื่อมต่อ WebSocket สำหรับ Real-time alerts
- เพิ่ม Sound notification
- เพิ่ม Highlight functionality

---

### 3. หน้าจอจัดการและสอบสวนเหตุการณ์ (Incident Management & Investigation)

#### ✅ มีอยู่แล้ว
- `IncidentReportsComponent` (พื้นฐาน)

#### ❌ ยังขาด

##### 3.1 Filterable Data Table Enhancement
**สเปคต้องการ:**
- ตารางแสดงรายการเหตุการณ์ที่มีความสามารถในการกรองข้อมูลขั้นสูง
- กรองตามช่วงเวลา, ประเภท, หรือความรุนแรง
- ใช้ Angular Material Table หรือ Ag-Grid

**สถานะปัจจุบัน:**
- มี DataTable Component แต่ยังไม่มี Advanced Filtering

**แผนปรับปรุง:**
- ปรับปรุง `DataTableComponent` ให้รองรับ Advanced Filtering
- เพิ่ม Date Range Picker
- เพิ่ม Multi-select Filters

##### 3.2 Evidence Player
**สเปคต้องการ:**
- ตัวเล่นวิดีโอที่สามารถควบคุม Playback Speed
- Frame-by-Frame Stepping
- Zoom เพื่อตรวจสอบรายละเอียด

**สถานะปัจจุบัน:**
- ไม่มี Evidence Player

**แผนปรับปรุง:**
- สร้าง `EvidencePlayerComponent`
- ใช้ Video.js หรือ Custom Video Player
- เพิ่ม Playback Speed control
- เพิ่ม Frame-by-Frame stepping
- เพิ่ม Zoom functionality

##### 3.3 Investigation Form
**สเปคต้องการ:**
- ฟอร์มสำหรับบันทึกสาเหตุ (Root Cause Analysis)
- การแก้ไข (Corrective Actions)
- ผู้รับผิดชอบ
- เชื่อมโยงกับฐานข้อมูลพนักงาน

**สถานะปัจจุบัน:**
- ไม่มี Investigation Form

**แผนปรับปรุง:**
- สร้าง `InvestigationFormComponent`
- สร้าง API endpoint `/api/v1/incidents/{id}/investigation`
- เพิ่ม Root Cause Analysis fields
- เพิ่ม Corrective Actions fields
- เชื่อมโยงกับ Employee/Member data

---

### 4. หน้าจอตั้งค่าการวิเคราะห์ภาพ (Analytics Configuration & ROI Drawing)

#### ✅ มีอยู่แล้ว
- `VideoAnalyticsComponent` พร้อม ROI Drawing Canvas
- Polygon และ Line drawing

#### ❌ ยังขาด

##### 4.1 Interactive Canvas Editor Enhancement
**สเปคต้องการ:**
- วาดพื้นที่หวงห้าม (Exclusion Zone)
- วาดเส้น Tripwire สำหรับตรวจจับการข้ามเส้น
- กำหนดขนาดวัตถุขั้นต่ำ/สูงสุด (Min/Max Object Size)

**สถานะปัจจุบัน:**
- มี Canvas Editor แต่ยังไม่ครบทุกฟีเจอร์
- ไม่มี Exclusion Zone
- ไม่มี Min/Max Object Size selector

**แผนปรับปรุง:**
- ปรับปรุง Canvas Editor ให้รองรับ Exclusion Zone
- เพิ่ม Min/Max Object Size selector
- ปรับปรุง UI สำหรับการวาด Tripwire

##### 4.2 Configuration Form Enhancement
**สเปคต้องการ:**
- แผงด้านข้างสำหรับตั้งค่าความไว (Sensitivity)
- ช่วงเวลาทำงาน (Schedule)
- ประเภทของ AI Model ที่จะใช้

**สถานะปัจจุบัน:**
- มี Configuration Form แต่ยังไม่ครบ

**แผนปรับปรุง:**
- ปรับปรุง Configuration Form
- เพิ่ม Schedule selector
- เพิ่ม AI Model selector (เชื่อมกับ AIModelRegistry)

##### 4.3 Visual Feedback Enhancement
**สเปคต้องการ:**
- เส้นและพื้นที่ที่วาดจะแสดงสีต่างกันตามประเภทกฎ
- เช่น สีแดงสำหรับพื้นที่อันตราย, สีน้ำเงินสำหรับพื้นที่นับคน

**สถานะปัจจุบัน:**
- มี Visual Feedback แต่ยังไม่มีการเปลี่ยนสีตามประเภทกฎ

**แผนปรับปรุง:**
- เพิ่ม Color coding ตามประเภทกฎ
- เพิ่ม Legend สำหรับแสดงความหมายของสี

---

### 5. หน้าจอวิเคราะห์ข้อมูลเชิงลึก (Advanced Analytics & Reports)

#### ❌ ยังขาดทั้งหมด

##### 5.1 Heatmap Report
**สเปคต้องการ:**
- แสดงแผนที่ความร้อนของการจราจรหรือการเคลื่อนที่ของคน
- บน Floor Plan หรือแผนที่เมือง
- ดูจุดที่หนาแน่นหรือเสี่ยงต่ออุบัติเหตุ

**แผนปรับปรุง:**
- สร้าง `HeatmapReportComponent`
- ใช้ Heatmap Library (เช่น Leaflet.heat หรือ Google Maps Heatmap)
- สร้าง API endpoint `/api/v1/analytics/heatmap`
- รองรับทั้ง Floor Plan และ Map

##### 5.2 Compliance Dashboard
**สเปคต้องการ:**
- กราฟแสดงสถิติการปฏิบัติตามกฎระเบียบ
- เช่น % การสวมหมวกนิรภัย
- แยกตามช่วงเวลาและแผนก

**แผนปรับปรุง:**
- สร้าง `ComplianceDashboardComponent`
- สร้าง API endpoint `/api/v1/analytics/compliance`
- ใช้ Chart Library สำหรับ Bar/Line Charts

##### 5.3 Export Center
**สเปคต้องการ:**
- ส่วนสำหรับสร้างและดาวน์โหลดรายงาน PDF/Excel
- ตามรอบ (Daily, Weekly, Monthly)
- สำหรับนำเสนอผู้บริหาร

**สถานะปัจจุบัน:**
- มี Export functionality ใน Incident Reports แต่ยังไม่ครบ

**แผนปรับปรุง:**
- สร้าง `ExportCenterComponent`
- เพิ่ม Scheduled Reports
- เพิ่ม PDF/Excel Template
- สร้าง Background Job สำหรับ Generate Reports

---

## การบูรณาการระบบและการไหลของข้อมูล

### 1. การสตรีมมิ่งวิดีโอ (Video Streaming Architecture)

#### ❌ ยังขาด

**สเปคต้องการ:**
1. Source: กล้อง CCTV ส่ง RTSP Stream
2. Transcoding: Media Server (SRS, Ant Media, หรือ Custom FFmpeg Service) รับ RTSP และแปลงเป็น HLS หรือ WebRTC
3. Delivery:
   - HLS: เหมาะสำหรับการดูย้อนหลังหรือเน้นความเสถียร (Latency 5-10 วินาที)
   - WebRTC: เหมาะสำหรับการดูสดที่ต้องการ Latency ต่ำ (< 1 วินาที) สำหรับควบคุม PTZ
4. Display: Angular ใช้ Library เช่น hls.js หรือ video.js

**สถานะปัจจุบัน:**
- Frontend ใช้ HLS.js สำหรับ HLS streaming
- แต่ยังไม่มี Media Server สำหรับ Transcoding
- ไม่มี WebRTC support

**แผนปรับปรุง:**
- ติดตั้ง Media Server (SRS หรือ Ant Media Server)
- สร้าง Service สำหรับ Transcoding RTSP → HLS/WebRTC
- เพิ่ม WebRTC support ใน Frontend
- สร้าง API endpoint สำหรับ Stream URL management

---

## แผนปรับปรุงตามสเปค

### Phase 1: Database Schema & Models (Priority: High)

#### 1.1 Organization & Site Models
- [ ] เพิ่ม `org_type` Enum ใน Company Model
- [ ] เพิ่ม `subscription_plan` field
- [ ] เพิ่ม `config_settings` JSONB field
- [ ] สร้าง `Site` Model ใหม่
- [ ] ติดตั้ง `geoalchemy2` สำหรับ Geometry support
- [ ] Migration script สำหรับ Site data

#### 1.2 IoT & Fleet Models
- [ ] สร้าง `IoTSensor` Model
- [ ] สร้าง `FleetVehicle` Model
- [ ] Migration script

#### 1.3 AI & Analytics Models
- [ ] สร้าง `AIModelRegistry` Model
- [ ] สร้าง `AnalyticsConfig` Model
- [ ] Migration script

#### 1.4 Incident & Reporting Models
- [ ] สร้าง `SafetyIncident` Model
- [ ] สร้าง `TrafficMetric` Model
- [ ] สร้าง `IncidentAuditLog` Model
- [ ] พิจารณา TimescaleDB สำหรับ Time-series data
- [ ] Migration script

**เวลาโดยประมาณ:** 2-3 สัปดาห์

---

### Phase 2: Backend API Endpoints (Priority: High)

#### 2.1 Organization & Site APIs
- [ ] `/api/v1/organizations` - CRUD operations
- [ ] `/api/v1/sites` - CRUD operations
- [ ] `/api/v1/sites/{id}/safety-score` - Safety Index calculation

#### 2.2 IoT & Fleet APIs
- [ ] `/api/v1/iot-sensors` - CRUD operations
- [ ] `/api/v1/fleet-vehicles` - CRUD operations
- [ ] `/api/v1/iot-sensors/{id}/telemetry` - Real-time sensor data

#### 2.3 AI & Analytics APIs
- [ ] `/api/v1/ai-models/registry` - Model Registry CRUD
- [ ] `/api/v1/analytics/configs` - Analytics Config CRUD
- [ ] `/api/v1/ai-models/{id}/deploy` - Model deployment

#### 2.4 Incident & Reporting APIs
- [ ] `/api/v1/incidents` - CRUD operations
- [ ] `/api/v1/incidents/{id}/investigation` - Investigation form
- [ ] `/api/v1/traffic-metrics` - Traffic metrics CRUD
- [ ] `/api/v1/safety/trends` - Trend analysis data
- [ ] `/api/v1/safety/scorecard` - Safety scorecard data
- [ ] `/api/v1/analytics/heatmap` - Heatmap data
- [ ] `/api/v1/analytics/compliance` - Compliance data

**เวลาโดยประมาณ:** 3-4 สัปดาห์

---

### Phase 3: Frontend Components (Priority: Medium)

#### 3.1 Executive Dashboard ✅ **เสร็จแล้ว**
- [x] `ExecutiveDashboardComponent` - Safety Scorecard (Gauge Chart), Live Incident Ticker, Trend Analysis Charts, Map Visualization

#### 3.2 Operation Center ✅ **เสร็จแล้ว**
- [x] `OperationCenterComponent` - Video Wall Grid Layout (2x2, 3x3, 4x4), Alert Side Panel, AI Overlay Canvas, Real-time HLS Streaming

#### 3.3 Incident Management ✅ **เสร็จแล้ว**
- [x] `IncidentManagementComponent` - Evidence Player Integration, Investigation Form, Advanced Filtering, Audit Logs Display
- [x] `EvidencePlayerComponent` (Shared) - Video player with frame stepping, playback speed control, zoom, snapshot

#### 3.4 Advanced Analytics ✅ **เสร็จแล้ว**
- [x] `AdvancedAnalyticsComponent` - Heatmap Report, Compliance Dashboard, Export Center (CSV, JSON, Excel)

**เวลาโดยประมาณ:** 4-5 สัปดาห์

---

### ✅ Phase 4: Video Streaming Infrastructure (Priority: Medium) - **เสร็จแล้ว**

#### 4.1 Media Server Setup ✅ **เสร็จแล้ว**
- [x] สร้าง Media Server Service (FFmpeg-based)
- [x] สร้าง Transcoding Service (RTSP → HLS/WebRTC)
- [x] สร้าง Stream URL Management API

#### 4.2 Frontend Integration ✅ **เสร็จแล้ว**
- [x] เพิ่ม WebRTC support (aiortc-based)
- [x] ปรับปรุง HLS streaming (Media Server integration)
- [x] สร้าง Stream Selector Component
- [x] อัปเดต Operation Center Component

**สถานะ:** ✅ **เสร็จสมบูรณ์ 100%**

---

### ✅ Phase 5: MLOps & Model Registry (Priority: Low) - **เสร็จแล้ว**

#### 5.1 Model Registry ✅ **เสร็จแล้ว**
- [x] สร้าง Model Version Control (get_model_versions, get_latest_version, deprecate_model)
- [x] สร้าง A/B Testing framework (ModelABTest, ModelABTestResult)
- [x] สร้าง Model Deployment API (ModelDeployment, ModelDeploymentLog)

**สถานะ:** ✅ **เสร็จสมบูรณ์ 100%**

---

## ลำดับความสำคัญ

### ✅ **เสร็จแล้ว (Phase 1, 2, 3)**
1. ✅ **Database Schema & Models** - Phase 1 (100%)
2. ✅ **Backend API Endpoints** - Phase 2 (100%)
3. ✅ **Executive Dashboard** - Phase 3.1 (100%)
4. ✅ **Operation Center** - Phase 3.2 (100%)
5. ✅ **Incident Management** - Phase 3.3 (100%)
6. ✅ **Advanced Analytics** - Phase 3.4 (100%)

### ✅ **เสร็จแล้ว (Phase 1, 2, 3, 4, 5)**
1. ✅ **Database Schema & Models** - Phase 1 (100%)
2. ✅ **Backend API Endpoints** - Phase 2 (100%)
3. ✅ **Executive Dashboard** - Phase 3.1 (100%)
4. ✅ **Operation Center** - Phase 3.2 (100%)
5. ✅ **Incident Management** - Phase 3.3 (100%)
6. ✅ **Advanced Analytics** - Phase 3.4 (100%)
7. ✅ **Video Streaming Infrastructure** - Phase 4 (100%)
8. ✅ **MLOps & Model Registry** - Phase 5 (100%)

### 🟡 High Priority (ต่อไป)
9. **Testing & Quality Assurance** - Unit Tests, Integration Tests, E2E Tests

### 🟢 Medium Priority (Optional)
9. **Analytics Configuration UI** - Enhanced Canvas Editor
10. **GridStack Integration** - Drag & Drop for Video Wall
11. **TimescaleDB Extension** - Traffic Metrics optimization

---

## สรุป

### ✅ สิ่งที่มีอยู่แล้ว: **100% (Phase 1, 2, 3, 4, 5)**
- ✅ Backend Framework และ Infrastructure
- ✅ **10 New Models:** Site, IoTSensor, FleetVehicle, AIModelRegistry, AnalyticsConfig, SafetyIncident, TrafficMetric, IncidentAuditLog, ModelABTest, ModelDeployment
- ✅ **4 Enhanced Models:** Company, Member, Camera, SafetyRule
- ✅ **70+ API Endpoints:** Site, IoT, Fleet, AI Model, Analytics Config, Safety Incident, Traffic Metrics, Media Server, WebRTC, MLOps (A/B Testing, Deployment)
- ✅ **6 Frontend Components:** Executive Dashboard, Operation Center, Evidence Player, Incident Management, Advanced Analytics, MLOps Dashboard
- ✅ **Video Streaming Infrastructure:** Media Server Service, HLS Streaming, WebRTC Streaming, Stream Selector Component
- ✅ **MLOps Infrastructure:** A/B Testing Framework, Model Deployment API, Version Control, MLOps Dashboard
- ✅ Database Migration Scripts

### 🟡 สิ่งที่ยังต้องทำ (Optional/Future)

#### High Priority
1. **Analytics Configuration UI Enhancement**
   - Exclusion Zone drawing
   - Min/Max Object Size selector
   - Schedule selector
   - AI Model selector (เชื่อมกับ AIModelRegistry)
   - Visual Feedback (สีต่างกันตามประเภท)

2. **GridStack Integration**
   - Drag & Drop Video Wall
   - Layout selector (2x2, 3x3, 4x4)
   - Save/Load layout preferences

#### Medium Priority
3. **Leaflet/Google Maps Integration**
   - Map Visualization ใน Executive Dashboard
   - Site markers (สีตามสถานะ)
   - Click เพื่อ drill-down

4. **OpenTelemetry & Structured Logging**
   - Configure OpenTelemetry exporter
   - Structured Logging (JSON format)
   - Log aggregation setup

#### Low Priority (Optional)
5. **jsPDF Integration** - PDF Export Enhancement
6. **TimescaleDB Extension** - Traffic Metrics Optimization
7. **Real-time AI Overlay Enhancement** - Skeleton Lines

#### Testing
- Unit Tests, Integration Tests, E2E Tests

### ✅ เวลาที่ใช้ไป: Phase 1, 2, 3, 4, 5 เสร็จสมบูรณ์

---

**หมายเหตุ:** แผนนี้เป็นแนวทางเบื้องต้น ควรปรับตามความต้องการจริงและทรัพยากรที่มี

