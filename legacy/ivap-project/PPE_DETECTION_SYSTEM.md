# PPE Detection System Documentation

## Overview
The PPE (Personal Protective Equipment) Detection System is a real-time computer vision module designed to detect safety violations in industrial environments. It specifically identifies whether workers are wearing required safety gear:
- **Helmets (Hard Hats)**
- **Safety Vests**

The system uses a hybrid approach combining frontend optimization, WebSocket real-time communication, and backend AI processing to deliver efficient and responsive monitoring.

## Architecture

### Frontend (Angular)
- **Component:** `PPEDetectionComponent` handles video capture, canvas rendering, and user interaction.
- **Service:** `PPEDetectionService` manages state (Signals), API communication, and data mapping.
- **Real-time:** `WebSocketService` maintains a persistent connection for receiving detection results and alerts instantly.
- **Optimization:**
  - **Image Resizing:** Video frames are resized (max 640px) and compressed (JPEG 0.7) before sending to reduce bandwidth.
  - **Throttling:** Detection requests are throttled to prevent API overload (adaptive interval based on processing time).
  - **Notification Cooldown:** Alerts are debounced to prevent spamming users for the same violation.

### Backend (FastAPI)
- **API Endpoint:** `/ai-models/ppe/detect` processes individual frames.
- **WebSocket Endpoint:** `/video-analytics/ws/{company_id}` broadcasts real-time results.
- **Processing:**
  - **YOLOv8:** Uses a fine-tuned YOLOv8 model for object detection.
  - **Confidence Threshold:** Filters low-confidence detections (< 0.5) to reduce false positives.
  - **Async Processing:** Uses `asyncio` for non-blocking I/O and model inference.
- **Data Management:**
  - **PostgreSQL:** Stores detection logs and alerts with optimized indexes.
  - **File Cleanup:** Automated scheduler removes old snapshots and video clips to save disk space.

## Key Features

### 1. Real-time Detection
- **Live Stream:** Captures video from the device camera (supports environment/rear camera).
- **Visual Feedback:**
  - **Bounding Boxes:** Color-coded boxes (Green=Compliant, Red=Violation) with semi-transparent fill for better visibility.
  - **Confidence Bars:** Visual progress bars indicating AI confidence level for each detection.
  - **Status Indicators:** Displays overall compliance status (Compliant, Partial, Non-Compliant).

### 2. Intelligent Alerting
- **Violation Detection:** Automatically identifies missing safety gear.
- **Snapshot Capture:** Saves an image of the violation for evidence.
- **Video Clip:** Records a short video clip surrounding the event.
- **Notifications:** Visual alerts on the dashboard using `NotificationService`.

### 3. Performance & Efficiency
- **Adaptive Frame Rate:** Adjusts detection frequency based on network and processing latency.
- **Bandwidth Optimization:** Reduces image payload size significantly.
- **Auto-Cleanup:** Background tasks automatically manage storage usage.

### 4. Statistics & Reporting
- **Dashboard:** Real-time statistics for the current session.
- **Historical Data:** Aggregated stats for the last 7 days.
- **Auto-Refresh:** Statistics update automatically every 30 seconds.

### 5. Robust Error Handling
- **Connection Recovery:** Intelligent WebSocket reconnection with exponential backoff.
- **Camera Management:** Detailed error handling for permission denied, device not found, or in-use scenarios.
- **Stability Protection:** Automatic detection suspension after consecutive errors to prevent system freeze.


## Integration Guide

### WebSocket Integration
The frontend connects to the WebSocket server using the `WebSocketService`.
```typescript
// Subscribe to camera updates
this.wsService.subscribeToCamera(cameraId);

// Listen for messages
this.wsService.onMessage('video_frame').subscribe(msg => {
  // Handle detection result
});
```

### Component Usage
```html
<app-ppe-detection
  [mode]="'camera'"
  [autoDetect]="true"
  [detectionInterval]="1000"
  (ppeDetected)="onDetection($event)"
  (violationDetected)="onViolation($event)">
</app-ppe-detection>
```

## Troubleshooting

### Common Issues
1. **"Camera Access Denied":** Ensure browser permissions are granted.
2. **"Connection Lost":** Check network stability; WebSocket will attempt auto-reconnect.
3. **"High Latency":** Reduce `detectionInterval` or check network bandwidth.

### Error Codes
- **NG0203:** Injection context error (fixed by moving logic to constructor).
- **InvalidTextRepresentation:** Enum mapping error (fixed by using `.value` for Enum queries).

## Future Improvements
- [ ] Multi-camera grid view.
- [ ] Custom ROI (Region of Interest) selection.
- [ ] Integration with access control systems (e.g., turnstiles).

