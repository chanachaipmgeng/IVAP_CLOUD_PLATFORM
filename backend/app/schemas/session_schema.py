"""Schemas for per-device JWT session list/revoke."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SessionResponse(BaseModel):
    jti: str
    typ: str = "access"
    created_at: int = Field(description="Unix epoch seconds (token iat)")
    ip: str | None = None
    user_agent: str | None = None
    device: str | None = None
    current: bool = False


class SessionListResponse(BaseModel):
    items: list[SessionResponse]
