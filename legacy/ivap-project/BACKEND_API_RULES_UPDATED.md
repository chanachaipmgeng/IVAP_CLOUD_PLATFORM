# Backend API Rules & Conventions - อัปเดตล่าสุด

**วันที่อัปเดต:** 2024  
**Version:** 2.0 (Phase 1, 2, 3 Complete)

---

## 1. Response Structure
- **Success:** Return Pydantic models or Dictionaries.
- **Error:** Use `error_handler` module. Do not raise raw HTTPExceptions manually.
  ```python
  # Good
  error_handler.not_found("User", user_id, request)
  
  # Bad
  raise HTTPException(status_code=404, detail="User not found")
  ```
- **Serialization:** Ensure all data types are JSON serializable.
  - **NumPy types:** Convert `np.int32`, `np.float32` to Python `int`, `float` explicitly.
  - **Date/Time:** Use ISO format strings.
- **Pagination:** Use `PaginatedResponse` structure:
  ```python
  {
    "items": [...],
    "total": 100,
    "page": 1,
    "size": 20,
    "total_pages": 5,
    "has_next": true,
    "has_prev": false
  }
  ```

---

## 2. Face Recognition & Biometrics
- **Engine:** Use **InsightFace (ArcFace)** via `onnxruntime-gpu`.
- **Embeddings:** Standard dimension is **512-d**.
- **Normalization:** Vectors MUST be L2 normalized before comparison/indexing.
- **Processing:** Use **In-Memory** processing for verification. Do not save temporary files.
- **Threshold:** Default verification threshold is **1.24** (Euclidean on normalized vectors).

---

## 3. Database & Models

### 3.1 ORM & Patterns
- **ORM:** Use SQLAlchemy AsyncIO.
- **Repositories:** Use Repository pattern for DB access.
- **Naming:** 
  - Tables: `snake_case` (e.g., `sites`, `iot_sensors`)
  - Columns: `snake_case` (e.g., `site_id`, `org_id`)
  - Classes: `PascalCase` (e.g., `Site`, `IoTSensor`)

### 3.2 Phase 1 & 2 Models (NEW)
- **Site Model:** ใช้ `org_id` (FK to `company.company_id`)
- **Multi-tenant:** ทุก model ต้องมี `company_id` หรือ `org_id` สำหรับ data segregation
- **JSONB Fields:** ใช้ JSONB สำหรับ flexible configurations:
  - `config_settings`, `connection_params`, `input_specs`, `roi_polygons`, `line_crossings`, `metadata`
- **Time-series Data:** `TrafficMetric` ใช้ composite primary key `(timestamp, site_id, lane_id)`
- **Foreign Keys:** ใช้ `CASCADE` สำหรับ child records, `SET NULL` สำหรับ optional relationships

### 3.3 Enums
- ใช้ PostgreSQL ENUM types สำหรับ type safety
- Enum types: `OrganizationType`, `SiteType`, `IoTDeviceType`, `IoTProtocol`, `FleetVehicleType`, `AIModelFramework`, `IncidentStatus`

---

## 4. File Handling
- **Uploads:** Use `UploadFile`.
- **Storage:** 
  - Permanent: `enrolled_images/{id}.jpg`
  - Temporary: Process in RAM (BytesIO).
- **Paths:** Return relative paths from API (e.g., `/enrolled_images/...`).

---

## 5. Security
- **Endpoints:** Protect sensitive endpoints with `Security(get_current_user, scopes=[...])`.
- **Logging:** Do not log raw sensitive data (passwords, binary image data).
- **Multi-tenant:** Always filter by `company_id` from JWT token.

---

## 6. Dependency Versions (Critical)
- **NumPy:** Keep at version **1.x** (e.g., `1.26.4`). Do not upgrade to 2.x without verifying ONNX/OpenCV compatibility.
- **ONNX Runtime:** Use `onnxruntime-gpu` version matching the host CUDA version.

---

## 7. Real-time Communication (WebSocket)
- **Connection:** Use `WebSocketManager` for all real-time features.
- **Infrastructure:** Use **Redis Pub/Sub** for broadcasting messages across multiple instances.
- **Topics:**
  - `video_frame`: For live detection overlays (bbox, confidence).
  - `alert`: For critical events (PPE violation, intrusion, safety incidents).
  - `face_detection`: For real-time face recognition results.
  - `camera_status`: For online/offline updates.
- **Client Handling:** Clients MUST subscribe to specific cameras using `subscribe_camera` message type.

---

## 8. Video Analytics Integration
- **Service Layer:** All camera and analytics operations MUST go through `VideoAnalyticsService`.
- **Camera Management:** Creating a camera in `DeviceService` should automatically register it in `VideoAnalyticsService` (or use shared DB models).
- **Alerts:** Use `SafetyIncident` model for comprehensive incident tracking. `VideoAlert` is still used for basic alerts.
- **Offline Analysis:** Use `VideoAnalysisJob` model for tracking background video processing tasks.

---

## 9. Safety & Advanced Analytics (Phase 1 & 2 Update)

### 9.1 Safety Rules
- **Model:** Use `SafetyRule` model for defining complex logic and automated responses (Action Plans).
- **Action Plans:** Must be stored as JSONB in `action_plan` field (e.g., `{"notify": ["sms"], "trigger_iot": "strobe"}`).
- **Logic:** Conditions must be stored in `condition_logic` field.
- **Site Association:** `site_id` is optional FK to `sites` table.

### 9.2 Camera Configuration
- **Dual Streams:** Use `rtsp_main_url` for high-res AI processing and `rtsp_sub_url` for low-res web display.
- **Metadata:** Always populate `vendor`, `model`, and `firmware_version` for asset management.
- **Site Association:** `site_id` is optional FK to `sites` table.
- **Capabilities:** Use `capabilities` JSONB field for camera-specific features.

### 9.3 Analytics Tasks & Configs
- **Precision:** Use `min_object_size` (JSONB) to filter noise based on pixel dimensions.
- **Tripwires:** Use `line_crossings` for directional counting or intrusion detection.
- **ROI:** Use `roi_polygons` for region of interest definition.
- **Model Selection:** Use `model_id` FK to `ai_model_registry` for AI model selection.

### 9.4 Safety Incidents
- **Model:** Use `SafetyIncident` for comprehensive incident tracking (replaces/enhances `VideoAlert`).
- **Investigation:** Use `updateInvestigation()` endpoint for root cause analysis.
- **Audit Trail:** Use `IncidentAuditLog` for tracking all incident changes.
- **Status Flow:** `new` → `ack` → `investigating` → `closed`

### 9.5 Traffic Metrics
- **Model:** Use `TrafficMetric` for time-series traffic data.
- **Composite Key:** Primary key is `(timestamp, site_id, lane_id)`.
- **Optimization:** Consider TimescaleDB extension for better performance.

---

## 10. Observability & Monitoring (Phase 3 Update)
- **Tracing:** Use **OpenTelemetry** for distributed tracing.
- **Instrumentation:** Ensure all new services are instrumented (FastAPI, SQLAlchemy, Redis).
- **Logging:** Use structured JSON logging (`structlog` or equivalent) for production.
- **Metrics:** Expose Prometheus metrics at `/metrics`.

---

## 11. MLOps & Model Registry (Phase 5 Update)

### 11.1 A/B Testing Framework
- **Models:** `ModelABTest`, `ModelABTestResult`
- **Service:** `ModelABTestService` สำหรับจัดการ A/B tests
- **Features:**
  - Traffic splitting (configurable percentage)
  - Consistent hashing for fair comparison
  - Test summary statistics
  - Result tracking per camera
- **Endpoints:** `/api/v1/mlops/ab-tests/*` (10 endpoints)

### 11.2 Model Deployment
- **Models:** `ModelDeployment`, `ModelDeploymentLog`
- **Service:** `ModelDeploymentService` สำหรับจัดการ deployments
- **Features:**
  - Multi-environment deployment (production, staging, development)
  - Automatic rollback to previous version
  - Deployment logs and audit trail
  - Health check support
- **Endpoints:** `/api/v1/mlops/deployments/*` (9 endpoints)

### 11.3 Model Version Control
- **Methods:** `get_model_versions()`, `get_latest_version()`, `deprecate_model()`
- **Endpoints:** `/api/v1/ai-models/registry/{model_name}/versions`, `/latest`, `/deprecate`

## 12. Video Streaming Infrastructure (Phase 4 Update)

### 11.1 Media Server Service
- **Service:** `MediaServerService` สำหรับ RTSP → HLS transcoding
- **Formats:** HLS (HTTP Live Streaming), WebRTC (Real-time), DASH
- **Quality Presets:** Low (480p), Medium (720p), High (1080p), Original
- **FFmpeg:** ใช้ FFmpeg สำหรับ transcoding RTSP streams

### 11.2 WebRTC Service
- **Service:** `WebRTCService` สำหรับ low-latency streaming (< 1 second)
- **Library:** aiortc (Python WebRTC implementation)
- **Use Cases:** PTZ control, real-time monitoring
- **Signaling:** SDP offer/answer exchange via REST API
- **ICE Candidates:** NAT traversal support

### 11.3 Stream Management
- **Start Stream:** `POST /api/v1/media/streams/start`
- **Stop Stream:** `POST /api/v1/media/streams/{camera_id}/stop`
- **Stream Status:** `GET /api/v1/media/streams/{camera_id}/status`
- **List Streams:** `GET /api/v1/media/streams`
- **Stop All:** `POST /api/v1/media/streams/stop-all`

### 11.4 WebRTC Endpoints
- **Create Offer:** `POST /api/v1/media/webrtc/offer`
- **Set Answer:** `POST /api/v1/media/webrtc/answer`
- **Add ICE Candidate:** `POST /api/v1/media/webrtc/ice-candidate`
- **Session Status:** `GET /api/v1/media/webrtc/sessions/{session_id}/status`
- **Close Session:** `POST /api/v1/media/webrtc/sessions/{session_id}/close`
- **List Sessions:** `GET /api/v1/media/webrtc/sessions`

### 11.5 Static File Serving
- **HLS Files:** `/media/hls/{camera_id}/stream.m3u8`
- **Configuration:** `MEDIA_OUTPUT_DIR`, `MEDIA_SERVER_URL` in settings

## 12. API Endpoints (Phase 2 Update)

### 11.1 Site Management (`/api/v1/sites`)
- `POST /api/v1/sites` - Create site
- `GET /api/v1/sites` - List sites
- `GET /api/v1/sites/{site_id}` - Get site
- `PUT /api/v1/sites/{site_id}` - Update site
- `DELETE /api/v1/sites/{site_id}` - Delete site
- `GET /api/v1/sites/{site_id}/statistics` - Get statistics

### 11.2 Safety Incidents (`/api/v1/incidents`)
- `POST /api/v1/incidents` - Create incident
- `GET /api/v1/incidents` - List incidents (with filters)
- `GET /api/v1/incidents/{incident_id}` - Get incident
- `PUT /api/v1/incidents/{incident_id}` - Update incident
- `POST /api/v1/incidents/{incident_id}/investigation` - Update investigation
- `POST /api/v1/incidents/{incident_id}/resolve` - Resolve incident
- `GET /api/v1/incidents/{incident_id}/audit-logs` - Get audit logs

### 11.3 Safety Analytics (`/api/v1/safety`)
- `GET /api/v1/safety/trends` - Get incident trends
- `GET /api/v1/safety/scorecard` - Get safety scorecard

### 11.4 Other Endpoints
- IoT Sensors: `/api/v1/iot-sensors`
- Fleet Vehicles: `/api/v1/fleet-vehicles`
- AI Model Registry: `/api/v1/ai-models/registry`
- Analytics Configs: `/api/v1/analytics/configs`
- Traffic Metrics: `/api/v1/traffic-metrics`

---

## 14. Service Layer Patterns (Phase 2 Update)

### 12.1 BaseCrudService
- **Extend:** All new services should extend `BaseCrudService<T, TCreate, TUpdate>`
- **Snake Case:** Use `useSnakeCase: boolean = true` to match backend schemas
- **Methods:** `getAll()`, `getById()`, `create()`, `update()`, `delete()`, `getAllList()`, `count()`, `exists()`

### 12.2 Custom Methods
- Add custom methods for business logic (e.g., `getStatistics()`, `getTrends()`, `getScorecard()`)
- Use `skipTransform: true` option when calling API to preserve snake_case

---

## 15. Database Migrations (Phase 1, 2 & 5 Update)

### 13.1 Migration Scripts
- **Location:** `IVAP_SERVICE/migrations/versions/`
- **Latest:** `phase1_phase2_add_new_models.py` (Revision: `70d6deefd3a5`)
- **Run:** `alembic upgrade head`

### 13.2 Migration Best Practices
- Always test migrations on development database first
- Use `DO $$ BEGIN ... EXCEPTION ... END $$;` for safe enum creation
- Use `CASCADE` for child records, `SET NULL` for optional relationships
- Create indexes for foreign keys and frequently queried columns

---

## 16. Frontend Integration (Phase 3, 4 & 5 Update)

### 15.1 Video Streaming Services
- **MediaServerService:** สำหรับ HLS streaming management
- **WebRTCService:** สำหรับ WebRTC peer connections
- **StreamSelectorComponent:** UI component สำหรับเลือก format และ quality

### 15.2 Stream Formats
- **HLS:** เหมาะสำหรับ stable streaming (latency 5-10s)
- **WebRTC:** เหมาะสำหรับ real-time streaming (latency < 1s)
- **Auto-fallback:** WebRTC → HLS หาก WebRTC ล้มเหลว

### 15.3 Operation Center Integration
- **Video Wall:** รองรับ HLS และ WebRTC streaming
- **Stream Selection:** ผู้ใช้สามารถเลือก format และ quality ได้
- **Real-time Updates:** WebSocket สำหรับ AI detections overlay

### 15.4 MLOps Dashboard Integration
- **MLOpsService:** สำหรับ A/B Testing และ Model Deployment
- **MLOpsDashboardComponent:** Dashboard สำหรับจัดการ AI models
- **Features:** Overview metrics, A/B Tests management, Deployments management, Models listing

### 14.1 API Service Usage
- **Base Service:** Use `ApiService` for all HTTP requests
- **Snake Case:** Use `skipTransform: true` option to preserve snake_case from backend
- **Error Handling:** Use `ErrorHandlerService.handleApiError()` for error handling

### 14.2 WebSocket Service
- **Method:** Use `WebSocketService.onMessage(type)` instead of `subscribe()`
- **Channels:** Subscribe to `alert`, `video_frame`, `camera_status`
- **Connection:** Auto-connects when user is logged in

### 14.3 Component Patterns
- **Base Component:** Extend `BaseComponent` for automatic cleanup
- **Signals:** Use Angular Signals for reactive state
- **Effects:** Use `effect()` for reactive side effects
- **TakeUntilDestroyed:** Use `takeUntilDestroyed()` for RxJS subscriptions

---

## 17. Code Style & Conventions

### 15.1 Python (Backend)
- **Type Hints:** Always use type hints
- **Async/Await:** Use async/await for all I/O operations
- **Docstrings:** Use docstrings for all functions and classes
- **Error Handling:** Use try/except with proper error messages

### 15.2 TypeScript (Frontend)
- **Types:** Always define interfaces/types
- **Signals:** Use signals for reactive state
- **Observables:** Use observables only for async operations (HTTP, WebSocket)
- **Imports:** Use standalone components, no NgModules

---

## 18. Testing Requirements

### 16.1 Backend
- Unit tests for services
- Integration tests for routes
- Database migration tests

### 16.2 Frontend
- Component unit tests
- Service unit tests
- E2E tests for critical flows

---

## 19. Documentation Requirements

### 17.1 API Documentation
- Swagger/OpenAPI documentation
- Endpoint descriptions
- Request/Response examples

### 17.2 Code Documentation
- Docstrings for all functions
- JSDoc comments for components
- README files for major features

---

**Version:** 4.0  
**Last Updated:** 2024  
**Status:** Phase 1, 2, 3, 4, 5 Complete

