"""
Enhanced health-check service – runs DB, Redis and GPU checks in parallel
and returns a structured report.
"""

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import redis.asyncio as aioredis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(
        self,
        db: Optional[AsyncSession] = None,
        redis: Optional[aioredis.Redis] = None,
    ):
        self.db = db
        self.redis = redis

    async def check_database(self) -> Dict[str, Any]:
        if not self.db:
            return {"status": "unknown", "message": "No DB session"}
        try:
            t0 = time.time()
            await self.db.execute(text("SELECT 1"))
            ms = round((time.time() - t0) * 1000, 2)
            return {"status": "healthy", "response_time_ms": ms}
        except Exception as exc:
            logger.error("DB health check failed: %s", exc)
            return {"status": "unhealthy", "error": str(exc)}

    async def check_redis(self) -> Dict[str, Any]:
        if not self.redis:
            return {"status": "unknown", "message": "No Redis connection"}
        try:
            t0 = time.time()
            await self.redis.ping()
            ms = round((time.time() - t0) * 1000, 2)
            return {"status": "healthy", "response_time_ms": ms}
        except Exception as exc:
            logger.error("Redis health check failed: %s", exc)
            return {"status": "unhealthy", "error": str(exc)}

    async def check_gpu(self) -> Dict[str, Any]:
        try:
            import torch
            if torch.cuda.is_available():
                return {
                    "status": "available",
                    "device_count": torch.cuda.device_count(),
                    "device_name": torch.cuda.get_device_name(0),
                }
            return {"status": "cpu_only"}
        except ImportError:
            return {"status": "not_installed"}

    async def comprehensive(self) -> Dict[str, Any]:
        t0 = time.time()
        db_result, redis_result, gpu_result = await asyncio.gather(
            self.check_database(),
            self.check_redis(),
            self.check_gpu(),
            return_exceptions=True,
        )
        for name, result in [("db", db_result), ("redis", redis_result), ("gpu", gpu_result)]:
            if isinstance(result, Exception):
                locals()[name + "_result"] = {"status": "error", "error": str(result)}

        statuses = [
            db_result.get("status", "unknown") if isinstance(db_result, dict) else "error",
            redis_result.get("status", "unknown") if isinstance(redis_result, dict) else "error",
        ]
        overall = (
            "unhealthy" if "unhealthy" in statuses or "error" in statuses
            else "degraded" if "degraded" in statuses
            else "healthy"
        )
        return {
            "status": overall,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "check_duration_ms": round((time.time() - t0) * 1000, 2),
            "components": {
                "database": db_result if isinstance(db_result, dict) else {"status": "error"},
                "redis": redis_result if isinstance(redis_result, dict) else {"status": "error"},
                "gpu": gpu_result if isinstance(gpu_result, dict) else {"status": "error"},
            },
        }
