# Phase 6.4: OpenTelemetry & Structured Logging (Observability) - Implementation Summary

## 📋 Overview

Phase 6.4 implements comprehensive observability infrastructure using OpenTelemetry for distributed tracing, Prometheus for metrics, and structured logging for better monitoring and debugging.

## ✅ Completed Features

### 1. OpenTelemetry Configuration (`IVAP_SERVICE/src/utils/observability.py`)

- **Setup Function**: `setup_opentelemetry()` - Configures OpenTelemetry with:
  - Resource attributes (service name, version, environment)
  - OTLP exporter for traces and metrics
  - Console exporter for development
  - Automatic instrumentation for FastAPI and SQLAlchemy

- **Tracing Utilities**:
  - `trace_function()` - Decorator for automatic function tracing
  - `trace_span()` - Context manager for custom spans
  - `add_span_attribute()` - Add attributes to current span
  - `add_span_event()` - Add events to current span

- **Instrumentation**:
  - `instrument_fastapi()` - Auto-instrument FastAPI routes
  - `instrument_sqlalchemy()` - Auto-instrument database queries

### 2. Prometheus Metrics (`IVAP_SERVICE/src/utils/metrics.py`)

- **HTTP Metrics**:
  - `http_requests_total` - Total HTTP requests by method, endpoint, status
  - `http_request_duration_seconds` - Request duration histogram

- **Database Metrics**:
  - `db_query_duration_seconds` - Query duration by operation and table
  - `db_connections_active` - Active database connections

- **Business Logic Metrics**:
  - `video_processing_duration_seconds` - Video processing time by model and operation
  - `ai_inference_duration_seconds` - AI inference time by model and version
  - `detection_count` - Total detections by type and model
  - `alert_count` - Total alerts by type and severity

- **WebSocket Metrics**:
  - `websocket_connections_active` - Active WebSocket connections
  - `websocket_messages_total` - Total messages by type

- **Media Server Metrics**:
  - `stream_active_count` - Active streams by type
  - `stream_bandwidth_bytes` - Bandwidth usage by stream type

- **System Metrics**:
  - `system_cpu_usage` - CPU usage percentage
  - `system_memory_usage` - Memory usage in bytes

- **Helper Functions**:
  - `track_http_request()` - Track HTTP request metrics
  - `track_db_query()` - Track database query metrics
  - `track_video_processing()` - Track video processing metrics
  - `track_ai_inference()` - Track AI inference metrics
  - `measure_time()` - Decorator to measure function execution time

### 3. Observability Middleware (`IVAP_SERVICE/src/middlewares/observability_middleware.py`)

- **HTTP Request Tracking**:
  - Automatic span creation for each HTTP request
  - Request attributes (method, URL, route, scheme, host)
  - Response attributes (status code, duration)
  - User and company context tracking
  - Error tracking with exception recording

- **Metrics Integration**:
  - Automatic Prometheus metrics collection
  - Request duration tracking
  - Status code tracking

### 4. Configuration Updates

- **Settings (`IVAP_SERVICE/src/config/settings.py`)**:
  - `OTLP_ENDPOINT` - OTLP collector endpoint URL
  - `OTEL_SERVICE_NAME` - Service name for resource attributes
  - `OTEL_SERVICE_VERSION` - Service version
  - `OTEL_ENABLE_CONSOLE` - Enable console exporter for development

- **Main Application (`IVAP_SERVICE/src/main.py`)**:
  - Integrated OpenTelemetry setup in startup event
  - Added ObservabilityMiddleware
  - Replaced manual OpenTelemetry setup with utility functions

### 5. Metrics Endpoint Updates

- **Metrics Routes (`IVAP_SERVICE/src/routes/metrics_routes.py`)**:
  - Updated `/metrics/prometheus` endpoint to use `get_metrics_response()`
  - Maintains existing performance, health, and database metrics endpoints

### 6. Service Integration Example

- **Media Server Service (`IVAP_SERVICE/src/services/media_server_service.py`)**:
  - Added `@trace_function` decorator to `start_hls_stream()`
  - Added `trace_span` context manager for detailed tracing
  - Integrated Prometheus metrics tracking
  - Added span attributes for stream information

## 📁 Files Created/Modified

### New Files:
1. `IVAP_SERVICE/src/utils/observability.py` - OpenTelemetry utilities
2. `IVAP_SERVICE/src/utils/metrics.py` - Prometheus metrics definitions
3. `IVAP_SERVICE/src/middlewares/observability_middleware.py` - HTTP request tracking middleware

### Modified Files:
1. `IVAP_SERVICE/src/config/settings.py` - Added OpenTelemetry configuration
2. `IVAP_SERVICE/src/main.py` - Integrated observability setup
3. `IVAP_SERVICE/src/routes/metrics_routes.py` - Updated Prometheus endpoint
4. `IVAP_SERVICE/src/services/media_server_service.py` - Added tracing example

## 🔧 Configuration

### Environment Variables

```bash
# OpenTelemetry Configuration
OTLP_ENDPOINT=http://localhost:4318  # OTLP collector endpoint
OTEL_SERVICE_NAME=ivap-service
OTEL_SERVICE_VERSION=1.0.0
OTEL_ENABLE_CONSOLE=false  # Set to true for development
ENVIRONMENT=production  # or development, staging
```

### OTLP Collector Setup (Optional)

For production, set up an OTLP collector to receive traces and metrics:

```yaml
# docker-compose.yml example
services:
  otel-collector:
    image: otel/opentelemetry-collector:latest
    ports:
      - "4318:4318"  # OTLP HTTP receiver
    volumes:
      - ./otel-collector-config.yaml:/etc/otel-collector-config.yaml
    command: ["--config=/etc/otel-collector-config.yaml"]
```

## 📊 Usage Examples

### 1. Tracing a Function

```python
from ..utils.observability import trace_function

@trace_function(span_name="process_video", attributes={"model": "yolo"})
async def process_video(video_path: str):
    # Your code here
    ...
```

### 2. Custom Span

```python
from ..utils.observability import trace_span, add_span_attribute

with trace_span("process_batch", attributes={"batch_size": 100}):
    add_span_attribute("batch.id", batch_id)
    # Your code here
    ...
```

### 3. Tracking Metrics

```python
from ..utils.metrics import track_video_processing, track_ai_inference

# Track video processing
track_video_processing("ffmpeg", "transcode", duration)

# Track AI inference
track_ai_inference("yolo-v8", "1.0.0", inference_time)
```

### 4. Measuring Function Time

```python
from ..utils.metrics import measure_time

@measure_time("process_detection")
async def process_detection(detection_data):
    # Your code here
    ...
```

## 🎯 Benefits

1. **Distributed Tracing**: Track requests across services and identify bottlenecks
2. **Performance Monitoring**: Monitor request durations, database queries, and business logic
3. **Error Tracking**: Automatic exception recording in spans
4. **Metrics Collection**: Prometheus-compatible metrics for dashboards
5. **Structured Logging**: JSON-formatted logs for easy parsing and analysis
6. **Context Propagation**: Automatic request ID and user context tracking

## 📈 Next Steps

1. **Setup OTLP Collector**: Configure OTLP collector for production
2. **Grafana Dashboards**: Create dashboards for metrics visualization
3. **Alerting Rules**: Configure Prometheus alerting rules
4. **Service Map**: Visualize service dependencies using traces
5. **Log Aggregation**: Integrate with ELK Stack or Loki for log aggregation

## 🔍 Monitoring Endpoints

- **Prometheus Metrics**: `GET /api/v1/metrics/prometheus`
- **Performance Metrics**: `GET /api/v1/metrics/performance`
- **Health Status**: `GET /api/v1/metrics/health`
- **Database Metrics**: `GET /api/v1/metrics/database`

## ✅ Status

**Phase 6.4: OpenTelemetry & Structured Logging - COMPLETED**

All observability infrastructure is in place and ready for production use. The system now provides comprehensive monitoring capabilities for distributed tracing, metrics collection, and structured logging.

