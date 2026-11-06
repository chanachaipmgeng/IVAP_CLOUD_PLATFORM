# System Integration Testing Guide

This guide explains how to run the integration tests for the IVAP Multi-Tenant System.

## Prerequisites

1.  **Docker Environment:** Ensure PostgreSQL (with pgvector) and Redis are running.
    ```bash
    docker-compose up -d db redis
    ```
2.  **Python Environment:** Ensure dependencies are installed.
    ```bash
    pip install -r requirements.txt
    pip install pytest pytest-asyncio httpx
    ```

## Running Tests

We have created specific integration tests for the new architecture components.

### 1. Multi-Tenancy & Data Isolation
Verifies that Row-Level Security (RLS) and Tenant Middleware correctly isolate data between tenants.

```bash
pytest tests/test_multitenant_integration.py
```

### 2. AI Pipeline & Tracking
Verifies the AI Model Manager, Object Detection, and DeepSORT Tracking pipeline.

```bash
pytest tests/test_ai_pipeline_integration.py
```

### 3. Billing & Webhooks
Verifies the Metering Service (Aggregation) and Webhook Dispatch (Celery).

```bash
pytest tests/test_billing_webhook_integration.py
```

## Manual Verification Steps

### 1. Verify Celery Worker
Start the Celery worker to process background tasks (Webhooks, Aggregation).

```bash
# Windows
celery -A src.config.celery_config worker --loglevel=info -P gevent

# Linux/Mac
celery -A src.config.celery_config worker --loglevel=info
```

### 2. Verify Celery Beat (Scheduled Tasks)
Start the Celery Beat scheduler for daily billing aggregation.

```bash
celery -A src.config.celery_config beat --loglevel=info
```

### 3. Verify Face Recognition (pgvector)
You can use the API to enroll a face and verify it.
1.  **Enroll:** `POST /api/v1/face/members/{id}/add-face`
2.  **Verify:** `POST /api/v1/face/verify/{id}`
3.  **Check Logs:** Ensure no "FAISS" logs appear, and "pgvector" or "Cosine Similarity" is mentioned.
