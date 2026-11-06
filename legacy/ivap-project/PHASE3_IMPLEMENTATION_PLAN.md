# Phase 3 Implementation Plan: Infrastructure & Scalability

**Objective:** Enhance system stability, performance, and observability using Redis and OpenTelemetry.

## 1. Real-time Communication (Redis Pub/Sub)
**Goal:** Enable scalable WebSocket broadcasting for alerts and live data.

### 1.1 Redis Integration
- [x] Install `redis` (Python client) and `aioredis`.
- [x] Configure Redis connection in `config/settings.py`.
- [x] Implement `RedisManager` service for Pub/Sub operations.

### 1.2 WebSocket Scaling
- [x] Update `WebSocketManager` to subscribe to Redis channels.
- [x] Modify `VideoAnalyticsService` to publish alerts/events to Redis instead of direct WS broadcast.
- [x] Ensure `video_frame` data is handled efficiently (via Redis Pub/Sub for scalability).

## 2. Observability (OpenTelemetry)
**Goal:** Gain insights into system performance and trace requests across services.

### 2.1 Instrumentation
- [x] Install `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`.
- [x] Configure OTel provider in `main.py` (Console exporter for dev, OTLP for prod).
- [x] Instrument SQLAlchemy for DB query tracing.

### 2.2 Logging & Metrics
- [x] Standardize logs to JSON format (structlog).
- [x] Expose Prometheus metrics endpoint (`/metrics/prometheus`).

## 3. Verification
- [x] Test WebSocket connection with multiple backend instances (simulated via script).
- [ ] Verify traces appear in console/collector (Requires running server).
- [ ] Check Redis message propagation (Requires running Redis server).

**Note:** Verification script `IVAP_SERVICE/scripts/verify_infrastructure.py` created. Run this after starting Redis server.
