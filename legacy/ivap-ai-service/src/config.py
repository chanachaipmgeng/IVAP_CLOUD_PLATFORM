"""
IVAP AI Microservice — Configuration
อ่านจาก environment (Docker / K8s)
"""
import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Service identity
SERVICE_NAME = "IVAP_AI_ENGINE"
VERSION = os.getenv("AI_SERVICE_VERSION", "1.0.0")

# Server
PORT = int(os.getenv("PORT", "5000"))
HOST = os.getenv("HOST", "0.0.0.0")

# Optional: API key for internal calls (main API can send X-AI-Service-Key)
AI_SERVICE_API_KEY = os.getenv("AI_SERVICE_API_KEY", "")

# Log level
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Model paths (used for readiness check)
PPE_MODEL_PATH = os.getenv("PPE_MODEL_PATH", "/app/models/ppe_detection.pt")
SMOKE_MODEL_PATH = os.getenv("SMOKE_MODEL_PATH", "/app/models/smoke_detection.pt")


def is_ready() -> bool:
    """Readiness: at least one model file exists or InsightFace root is available."""
    models_dir = Path("/app/models")
    ppe_exists = Path(PPE_MODEL_PATH).exists()
    smoke_exists = Path(SMOKE_MODEL_PATH).exists()
    insightface_ok = models_dir.exists() and any(models_dir.iterdir()) if models_dir.exists() else False

    ready = ppe_exists or smoke_exists or insightface_ok
    if not ready:
        logger.warning(
            "Readiness check failed: ppe=%s smoke=%s insightface_dir=%s",
            ppe_exists, smoke_exists, insightface_ok,
        )
    return ready
