# Phase 1 Implementation Plan: Model & Database Alignment

**Objective:** Align the current `IVAP_PROJECT` database schema and data models with the "Advanced AI Security System Architecture" document.

## 1. Database Schema Updates

### 1.1 Camera Model (`cameras` table)
**Goal:** Enhance asset management and bandwidth optimization capabilities.
- [x] Add `rtsp_main_url` (String): High-resolution stream for AI processing.
- [x] Add `rtsp_sub_url` (String): Low-resolution stream for Frontend display.
- [x] Add `vendor` (String): Camera manufacturer.
- [x] Add `model` (String): Camera model name.
- [x] Add `firmware_version` (String): For maintenance tracking.

### 1.2 Analytics Task Model (`analytics_tasks` table)
**Goal:** Improve detection precision and support advanced analytics features.
- [x] Add `min_object_size` (JSONB): To filter out small objects/noise (e.g., `{"width": 20, "height": 20}`).
- [x] Add `sensitivity` (Float): Separate from confidence threshold, for algorithm tuning (0.0 - 1.0).
- [x] Add `line_crossings` (JSONB): For tripwire and counting applications.

### 1.3 Safety Rule Model (`safety_rules` table) - **NEW**
**Goal:** Enable complex event logic and automated response systems.
- [x] Create new table `safety_rules`.
- [x] Fields:
  - `id` (UUID, PK)
  - `company_id` (UUID, FK)
  - `site_id` (UUID, Optional)
  - `name` (String)
  - `condition_logic` (JSONB): e.g., `{"AND": ["person_detected", "zone_danger"]}`
  - `severity` (String): Critical, High, Medium, Low
  - `action_plan` (JSONB): Automated responses e.g., `{"notify": ["sms", "email"], "trigger_iot": "strobe_light"}`
  - `schedule` (JSONB): Active hours.
  - `is_active` (Boolean)

## 2. Next Steps (Phase 2 Preparation)

### 2.1 Backend Logic Implementation
- Implement `SafetyRuleService` to evaluate `condition_logic` when events occur.
- Implement `ActionPlanExecutor` to handle automated responses (SMS, IoT triggers).

### 2.2 Frontend Integration
- Update `Camera Management` UI to support new fields (Vendor, Dual Streams).
- Update `Analytics Configuration` UI to allow drawing Tripwires and setting Min Object Size.
- Create `Safety Rules` management interface.

## 3. Verification
- Run database migrations (alembic) to apply schema changes.
- Verify that `VideoAnalyticsService` can read/write to new fields.
- Test `SafetyRule` creation via API.


