# Phase 1: Database Schema & Models - สรุปการดำเนินการ

**วันที่:** 2024  
**สถานะ:** ✅ เสร็จสมบูรณ์

---

## สรุปการดำเนินการ

### ✅ Phase 1.1: Organization & Site Models

#### 1. เพิ่ม Enums ใหม่
- `OrganizationType`: Industrial, SmartCity, Logistics
- `SiteType`: FactoryFloor, Intersection, Warehouse, Office, Parking, Outdoor, Other

#### 2. ปรับปรุง Company Model
- ✅ เพิ่ม `org_type` (Enum: OrganizationType)
- ✅ เพิ่ม `subscription_plan` (String)
- ✅ เพิ่ม `config_settings` (JSONB) - Global Config เช่น Theme, Default Language

#### 3. สร้าง Site Model ใหม่
- ✅ `id` (UUID, PK)
- ✅ `org_id` (UUID, FK → Company)
- ✅ `name` (String)
- ✅ `location` (JSONB) - GPS coordinates {"type": "Point", "coordinates": [lng, lat]}
- ✅ `address` (String)
- ✅ `site_type` (Enum: SiteType)
- ✅ `floor_plan_image_url` (String)
- ✅ `metadata` (JSONB) - จำนวนชั้น, พื้นที่ใช้สอย
- ✅ Relationships: cameras, iot_sensors, incidents

#### 4. ปรับปรุง Member Model
- ✅ เพิ่ม `preferences` (JSONB) - UI preferences เช่น Dashboard Layout

---

### ✅ Phase 1.2: IoT & Fleet Models

#### 1. เพิ่ม Enums ใหม่
- `IoTDeviceType`: Gas, Temp, PM2.5, Vibration, Noise, Humidity, Pressure, Motion, Other
- `IoTProtocol`: MQTT, Modbus, OPC-UA, HTTP, CoAP, Other
- `FleetVehicleType`: Truck, Excavator, Drone, Car, Motorcycle, Bus, Van, Forklift, Other

#### 2. สร้าง IoTSensor Model
- ✅ `id` (UUID, PK)
- ✅ `site_id` (UUID, FK → Site)
- ✅ `name` (String)
- ✅ `device_type` (Enum: IoTDeviceType)
- ✅ `protocol` (Enum: IoTProtocol)
- ✅ `connection_params` (JSONB) - Topic, IP, Port
- ✅ `calibration_date` (Date)
- ✅ `battery_level` (Float, Nullable)
- ✅ `is_active` (String)

#### 3. สร้าง FleetVehicle Model
- ✅ `id` (UUID, PK)
- ✅ `org_id` (UUID, FK → Company)
- ✅ `vin` (String, Unique)
- ✅ `plate_number` (String)
- ✅ `vehicle_type` (Enum: FleetVehicleType)
- ✅ `telematics_device_id` (String)
- ✅ `driver_id` (UUID, FK → CompanyEmployee, Nullable)
- ✅ `make`, `model`, `year` (String)
- ✅ `is_active` (String)

---

### ✅ Phase 1.3: AI & Analytics Models

#### 1. เพิ่ม Enums ใหม่
- `AIModelFramework`: PyTorch, TensorRT, ONNX, TensorFlow, OpenVINO, Other

#### 2. สร้าง AIModelRegistry Model
- ✅ `id` (UUID, PK)
- ✅ `name` (String)
- ✅ `version` (String)
- ✅ `framework` (Enum: AIModelFramework)
- ✅ `docker_image` (String)
- ✅ `input_specs` (JSONB) - Resolution, Color Space
- ✅ `supported_classes` (Array[String]) - e.g., ["helmet", "vest"]
- ✅ `description`, `model_path`, `model_size_mb` (String)
- ✅ `is_active` (String)
- ✅ Relationships: analytics_configs

#### 3. สร้าง AnalyticsConfig Model
- ✅ `id` (UUID, PK)
- ✅ `camera_id` (UUID, FK → Camera)
- ✅ `model_id` (UUID, FK → AIModelRegistry)
- ✅ `name` (String)
- ✅ `roi_polygons` (JSONB) - Canvas Coordinates (normalized 0-1)
- ✅ `line_crossings` (JSONB) - Line coordinates and direction
- ✅ `min_object_size` (JSONB) - Pixel dimensions
- ✅ `sensitivity` (Float) - Threshold 0.0-1.0
- ✅ `confidence_threshold` (Float)
- ✅ `max_object_size` (JSONB, Optional)
- ✅ `is_active` (String)
- ✅ Relationships: camera, model

#### 4. ปรับปรุง Camera Model
- ✅ เพิ่ม `site_id` (UUID, FK → Site)
- ✅ เพิ่ม `capabilities` (JSONB) - e.g., {"audio": true, "ptz": true}
- ✅ เพิ่ม Relationships: site, analytics_configs, incidents

---

### ✅ Phase 1.4: Incident & Reporting Models

#### 1. เพิ่ม Enums ใหม่
- `IncidentStatus`: New, Ack, Investigating, Closed

#### 2. สร้าง SafetyIncident Model
- ✅ `id` (UUID, PK)
- ✅ `timestamp` (Timestamp)
- ✅ `camera_id` (UUID, FK → Camera)
- ✅ `site_id` (UUID, FK → Site)
- ✅ `rule_id` (UUID, FK → SafetyRule)
- ✅ `incident_type` (String)
- ✅ `severity` (Enum: AlertSeverity)
- ✅ `snapshot_url` (String)
- ✅ `video_clip_url` (String)
- ✅ `metadata` (JSONB) - Bounding Boxes, Confidence Score
- ✅ `status` (Enum: IncidentStatus)
- ✅ `description`, `root_cause`, `corrective_actions` (Text)
- ✅ `assigned_to`, `resolved_by` (UUID, FK → Member)
- ✅ `resolved_at` (Timestamp)
- ✅ Relationships: camera, site, rule, assigned_user, resolver, audit_logs

#### 3. สร้าง TrafficMetric Model
- ✅ Composite Primary Key: `timestamp`, `site_id`, `lane_id`
- ✅ `vehicle_count` (Integer)
- ✅ `avg_speed` (Float)
- ✅ `occupancy` (Float)
- ✅ `vehicle_class_distribution` (JSONB)
- ✅ `peak_hour` (String)
- ✅ Indexes สำหรับ Query Performance
- ✅ Relationships: site

#### 4. สร้าง IncidentAuditLog Model
- ✅ `id` (UUID, PK)
- ✅ `incident_id` (UUID, FK → SafetyIncident)
- ✅ `user_id` (UUID, FK → Member)
- ✅ `action` (String) - e.g., "Changed status to Closed"
- ✅ `comment` (Text)
- ✅ `timestamp` (Timestamp)
- ✅ `old_value`, `new_value` (String)
- ✅ Relationships: incident, user

#### 5. ปรับปรุง SafetyRule Model
- ✅ เปลี่ยน `site_id` จาก nullable UUID เป็น FK → Site
- ✅ เพิ่ม Relationships: site, incidents

---

## ไฟล์ที่สร้าง/แก้ไข

### ไฟล์ใหม่ (8 ไฟล์)
1. `IVAP_SERVICE/src/models/site.py`
2. `IVAP_SERVICE/src/models/iot_sensor.py`
3. `IVAP_SERVICE/src/models/fleet_vehicle.py`
4. `IVAP_SERVICE/src/models/ai_model_registry.py`
5. `IVAP_SERVICE/src/models/analytics_config.py`
6. `IVAP_SERVICE/src/models/safety_incident.py`
7. `IVAP_SERVICE/src/models/traffic_metric.py`
8. `IVAP_SERVICE/src/models/incident_audit_log.py`

### ไฟล์ที่แก้ไข (5 ไฟล์)
1. `IVAP_SERVICE/src/models/enums.py` - เพิ่ม Enums ใหม่
2. `IVAP_SERVICE/src/models/company.py` - เพิ่ม org_type, subscription_plan, config_settings
3. `IVAP_SERVICE/src/models/member.py` - เพิ่ม preferences
4. `IVAP_SERVICE/src/models/video_analytics.py` - เพิ่ม relationships และ fields
5. `IVAP_SERVICE/src/models/__init__.py` - Import Models ใหม่

---

## ขั้นตอนต่อไป (Phase 2)

### 1. สร้าง Database Migration
- สร้าง Alembic migration script สำหรับ Models ใหม่
- รัน migration เพื่อสร้าง tables ใน database

### 2. สร้าง Schemas (Pydantic)
- สร้าง Request/Response schemas สำหรับ Models ใหม่
- Validation และ serialization

### 3. สร้าง Services
- SiteService
- IoTSensorService
- FleetVehicleService
- AIModelRegistryService
- AnalyticsConfigService
- SafetyIncidentService
- TrafficMetricService
- IncidentAuditLogService

### 4. สร้าง API Routes
- `/api/v1/sites`
- `/api/v1/iot-sensors`
- `/api/v1/fleet-vehicles`
- `/api/v1/ai-models/registry`
- `/api/v1/analytics/configs`
- `/api/v1/incidents`
- `/api/v1/traffic-metrics`
- `/api/v1/incidents/{id}/audit-logs`

---

## หมายเหตุสำคัญ

### 1. Geometry Support
- ตอนนี้ใช้ JSONB สำหรับเก็บ coordinates: `{"type": "Point", "coordinates": [lng, lat]}`
- สำหรับ PostGIS support แบบเต็มรูปแบบ ต้องติดตั้ง `geoalchemy2` และเปลี่ยนเป็น `Geometry` column type

### 2. Time-series Database
- `TrafficMetric` Model ใช้ Composite Primary Key สำหรับ time-series data
- พิจารณาใช้ **TimescaleDB** extension สำหรับ PostgreSQL เพื่อประสิทธิภาพที่ดีขึ้น
- หรือใช้ **InfluxDB** แยกสำหรับ time-series data

### 3. Relationships
- ทุก Model มี relationships ที่ถูกต้องแล้ว
- ใช้ `cascade="all, delete-orphan"` สำหรับ child records
- ใช้ `ondelete="SET NULL"` สำหรับ optional foreign keys

---

## สรุป

✅ **Phase 1 เสร็จสมบูรณ์แล้ว!**

- สร้าง Models ใหม่ 8 ตัว
- ปรับปรุง Models เดิม 3 ตัว
- เพิ่ม Enums ใหม่ 7 ตัว
- อัปเดต relationships ครบถ้วน

**พร้อมสำหรับ Phase 2: Backend API Endpoints**

