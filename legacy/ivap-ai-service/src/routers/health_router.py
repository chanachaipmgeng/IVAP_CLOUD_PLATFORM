from fastapi import APIRouter, HTTPException

from ..config import SERVICE_NAME, VERSION, is_ready

router = APIRouter()


@router.get("/")
def root():
    return {"status": "running", "service": SERVICE_NAME, "version": VERSION}


@router.get("/health")
def health():
    return {"status": "healthy", "service": SERVICE_NAME}


@router.get("/ready")
def ready():
    if not is_ready():
        raise HTTPException(status_code=503, detail="Service not ready")
    return {"status": "ready", "service": SERVICE_NAME}


@router.get("/version")
def version():
    return {"service": SERVICE_NAME, "version": VERSION}
