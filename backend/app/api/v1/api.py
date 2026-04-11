from fastapi import APIRouter

from app.api.v1.endpoints import auth, cameras, users, websockets

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(cameras.router)
api_router.include_router(websockets.router)
