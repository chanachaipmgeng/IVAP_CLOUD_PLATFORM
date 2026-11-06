"""
IVAP AI Microservice — แยกบริการ AI (Object Detection, Face, PPE ฯลฯ)
Main API เรียกผ่าน HTTP; รันแยก container ได้
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .config import SERVICE_NAME, VERSION, AI_SERVICE_API_KEY
from .routers import health_router, face_router, ppe_router, smoke_router, object_router

app = FastAPI(
    title=SERVICE_NAME,
    version=VERSION,
    description="Microservice for object detection, face embedding, PPE, smoke/fire detection. Called by IVAP main API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROTECTED_PREFIXES = ("/detect/", "/face/")


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Validate X-AI-Service-Key header on inference endpoints when key is configured."""

    async def dispatch(self, request: Request, call_next):
        if not AI_SERVICE_API_KEY:
            return await call_next(request)
        if not any(request.url.path.startswith(p) for p in PROTECTED_PREFIXES):
            return await call_next(request)
        key = request.headers.get("X-AI-Service-Key", "")
        if key != AI_SERVICE_API_KEY:
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing AI service API key"})
        return await call_next(request)


app.add_middleware(APIKeyMiddleware)

app.include_router(health_router.router)
app.include_router(face_router.router)
app.include_router(ppe_router.router)
app.include_router(smoke_router.router)
app.include_router(object_router.router)
