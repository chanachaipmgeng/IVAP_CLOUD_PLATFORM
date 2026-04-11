"""
Response helpers – standardised JSON envelopes for success, error and
paginated responses.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi.responses import JSONResponse


def success_response(
    data: Any = None,
    message: str = "Success",
    status_code: int = 200,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "data": data,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


def error_response(
    message: str,
    status_code: int = 400,
    code: Optional[str] = None,
    details: Optional[dict] = None,
    request_id: Optional[str] = None,
) -> JSONResponse:
    payload: dict[str, Any] = {
        "success": False,
        "error": {
            "code": code or f"HTTP_{status_code}",
            "message": message,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if details:
        payload["error"]["details"] = details
    if request_id:
        payload["request_id"] = request_id
    return JSONResponse(status_code=status_code, content=payload)


def paginated_response(
    items: list,
    total: int,
    page: int,
    size: int,
    status_code: int = 200,
) -> JSONResponse:
    total_pages = (total + size - 1) // size if size > 0 else 0
    return JSONResponse(
        status_code=status_code,
        content={
            "items": items,
            "total": total,
            "page": page,
            "size": size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
    )
