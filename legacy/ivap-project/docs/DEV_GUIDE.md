# IVAP Development Guide

## 🚀 Running the System Locally

Since we have moved heavy AI processing to background workers, you now need to run both the **API Server** and the **Celery Worker**.

### Quick Start (Windows)

We have created a helper script to run everything at once:

```powershell
.\run_dev.ps1
```

This script will:
1. Check for Redis (warns if missing).
2. Open a new window for **Celery Worker** (handles AI tasks).
3. Open a new window for **Celery Beat** (handles scheduled tasks).
4. Start the **FastAPI Server** in the current window.

### Manual Start

If you prefer running commands manually:

**1. Start Redis** (Required)
Ensure Redis is running on `localhost:6379`.

**2. Start Celery Worker** (For AI Processing)
```bash
cd IVAP_SERVICE
celery -A src.config.celery_config worker --loglevel=info --pool=solo
```
*Note: On Windows, use `--pool=solo` to avoid known issues with Celery.*

**3. Start Celery Beat** (For Scheduled Tasks)
```bash
cd IVAP_SERVICE
celery -A src.config.celery_config beat --loglevel=info
```

**4. Start API Server**
```bash
cd IVAP_SERVICE
python run_server.py
```
