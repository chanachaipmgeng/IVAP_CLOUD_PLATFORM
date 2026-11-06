"""
Structured logging utilities – JSON-formatted log output with consistent
fields for request tracing, error correlation and metric capture.
"""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from app.utils.log_scrub import (
    install_pii_log_masking,
    pii_masking_enabled,
    redact_value,
    scrub_text,
)


class StructuredFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects."""

    _SKIP_KEYS = frozenset(
        {
            "name",
            "msg",
            "args",
            "created",
            "filename",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "thread",
            "threadName",
            "exc_info",
            "exc_text",
            "stack_info",
            "funcName",
            "taskName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        for key, value in record.__dict__.items():
            if key not in self._SKIP_KEYS:
                data[key] = value

        if pii_masking_enabled():
            data["message"] = scrub_text(data["message"])
            if "exception" in data:
                data["exception"] = scrub_text(data["exception"])
            for key in list(data.keys()):
                if key not in {"message", "exception"}:
                    data[key] = redact_value(key, data[key])
        return json.dumps(data, default=str)


def setup_structured_logging(
    level: int = logging.INFO,
    json_format: bool = True,
) -> logging.Logger:
    root = logging.getLogger()
    root.setLevel(level)
    for handler in root.handlers[:]:
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(
        StructuredFormatter()
        if json_format
        else logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    root.addHandler(handler)
    install_pii_log_masking()
    return root


# ---------------------------------------------------------------------------
# Convenience helpers used by StructuredLoggingMiddleware
# ---------------------------------------------------------------------------


def log_request(request_id: str, method: str, path: str, **kwargs: Any) -> None:
    logger = logging.getLogger("http.request")
    logger.info(
        "HTTP request",
        extra={"request_id": request_id, "method": method, "path": path, **kwargs},
    )


def log_response(
    request_id: str, status_code: int, response_time_ms: float, **kwargs: Any
) -> None:
    logger = logging.getLogger("http.response")
    level = (
        logging.ERROR
        if status_code >= 500
        else logging.WARNING
        if status_code >= 400
        else logging.INFO
    )
    logger.log(
        level,
        "HTTP response",
        extra={
            "request_id": request_id,
            "status_code": status_code,
            "response_time_ms": response_time_ms,
            **kwargs,
        },
    )


def log_error(request_id: str | None, error: Exception, **kwargs: Any) -> None:
    logger = logging.getLogger("error")
    logger.error(
        "Error occurred",
        exc_info=error,
        extra={
            "request_id": request_id,
            "error_type": type(error).__name__,
            "error_message": str(error),
            **kwargs,
        },
    )
