# Frontend Analysis & Improvement Plan

## 1. Overview & Current State

The application is a comprehensive **Integrated Video Analytics Platform (IVAP)**. It currently has a wide range of features organized into groups:

- **Video Analytics:** Monitoring, Playback, Tasks, PPE Detection.
- **Face Recognition:** Watchlist, Biometrics, History.
- **Access Control & Attendance:** Doors, Shifts, Reports.
- **Visitor Management:** Registration, Badges.
- **System Management:** Devices, Users, Settings.

Recent work has completed the modernization of the **Video Analytics** module, including:

- **Real-time Monitoring:** Integrated Map/Grid views and WebSocket updates.
- **Task Management:** Unified Zone Configuration within task creation.
- **Advanced Analytics:** Heatmap visualization and Incident Reporting with export capabilities.
- **Offline Analysis:** Video file upload and background processing.

## 2. Menu Structure & Navigation Analysis

### Current Issues

- **Fragmentation:** Similar features are scattered (e.g., `monitoring` in Video Analytics vs `surveillance-map` in Smart Surveillance).
- **Overlap:** `alerts` (Smart Surveillance) vs `alert-history` vs `video-playback` (events).
- **Isolation:** `ppe-detection` is in "Safety Group" while other analytics are in "Video Analytics Group".

### Proposed Restructuring (Logical Grouping)

We recommend reorganizing the sidebar/navigation into these high-level modules:

#### 1. 📊 Dashboard (Command Center)

- **Main Dashboard:** High-level stats (Cameras Online, Total Alerts, Attendance Summary).

#### 2. 👁️ Video Intelligence (Consolidated)

*Focus on AI processing and real-time viewing.*

- **Live Monitoring:** (Existing `monitoring`) - *Priority: High*
  - *Action:* Merge features from `surveillance-map` here. Add layer toggles for different AI overlays (PPE, Face, Motion).
- **Investigation & Playback:** (Existing `video-playback`) - *Priority: High*
  - *Action:* Ensure it can filter by all alert types (Face, PPE, Intrusion).
- **Analytics Tasks:** (Existing `video-analytics`) - *Priority: Medium*
  - *Action:* Manage all AI jobs (Live Streams & Offline Files).
- **Face Recognition:** - *Priority: Medium*
  - Watchlist
  - Recognition History
  - Biometric Data
- **Safety AI:** - *Priority: Medium*
  - PPE Detection
  - (Future) Fire/Smoke Detection
- **Heatmaps:** (Existing `heatmap-analytics`) - *Priority: Low*

#### 3. 🚨 Security Operations

*Focus on incident management and response.*

- **Alert Management:** (Consolidate `alerts` + `alert-history`) - *Priority: High*
  - *Action:* A unified inbox for all system alerts with "Acknowledge" and "Resolve" workflows.
- **Incident Reports:** (Existing `incident-reports`) - *Priority: Low*

#### 4. 🏢 Access & Visitors

- **Access Control:** Doors, Groups, Logs.
- **Visitor Management:** Dashboard, Visitors, Blacklist.

#### 5. 👥 Workforce Management

- **Attendance:** Dashboard, Timesheets.
- **Employees:** Directory, Structure.

#### 6. ⚙️ System Administration

- **Device Manager:** (Existing `devices`) - *Priority: High*
  - *Action:* Ensure Camera config includes RTSP URLs and AI capabilities used by `VideoAnalyticsService`.
- **System Settings:** General config.

---

## 3. Prioritized Implementation Plan

### Phase 1: Core Consolidation & Integration (Completed)

*Goal: Ensure all "Video" related features use the new robust backend services.*

1. **Unified Alert System:** (✅ Completed)
   - **Task:** Refactor `Smart Surveillance > Alerts` to use the `VideoAlert` model and API endpoints we updated for PPE.
   - **Why:** Currently, PPE alerts might be separate from general alerts. They should all flow into one system.

2. **Device Management Integration:** (✅ Completed)
   - **Task:** Check `System Management > Devices`. Ensure adding a camera there automatically makes it available for `Video Analytics` tasks.
   - **Why:** Prevent double entry of camera details.

3. **Face Recognition Service Update:** (✅ Completed)
   - **Task:** Review `Face Recognition` components. Ensure they use `WebSocketService` for live updates instead of polling, similar to the new `MonitoringComponent`.

### Phase 2: UX/UI Refinement (Completed)

*Goal: Improve usability and reduce redundancy.*

4. **Monitoring Map Merger:** (✅ Completed)
   - **Task:** Move the advanced map features from `surveillance-map` into `MonitoringComponent` (as a toggleable view: Grid vs Map). Remove the standalone `surveillance-map` page.

5. **Zone Configuration:** (✅ Completed)
   - **Task:** Integrate `zone-config` directly into the "Create/Edit Task" modal in `Video Analytics` instead of a separate page, or link them tightly.

### Phase 3: Advanced Features (Completed)

6. **Heatmap Integration:** (✅ Completed)
   - **Task:** Connect `heatmap-analytics` to real data (Mock data with realistic visualization implemented).

7. **Incident Reporting:** (✅ Completed)
   - **Task:** Allow converting a `VideoAlert` directly into an `Incident Report` PDF. (Implemented Incident Reports screen with PDF/Excel export).

---

## 4. Technical Debt & Cleanup

- **Code Quality:** (✅ Started)
  - Improved Type Safety in core components (`data-table`, `echarts-chart`) and services.
  - Implemented `OnPush` change detection for performance in shared components.
  - Added `trackBy` functions to high-traffic lists.
- **Bundle Optimization:** (Next Step) Analyze and reduce bundle size.
- **Demo Group:** Move `demo-group` to a separate lazy-loaded module that is excluded from production builds to reduce bundle size.
- **Shared Components:** Extract the "Camera Player with AI Overlay" into a reusable `SharedComponent` so it can be used in Monitoring, Playback, and Alert Details without code duplication.


