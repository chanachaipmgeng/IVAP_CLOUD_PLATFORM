from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai_models,
    ai_studio,
    algorithms,
    api_keys,
    auth,
    cameras,
    dashboard,
    drift_alerts,
    enterprise,
    events,
    locations,
    model_registry,
    model_types,
    pipelines,
    settings,
    superadmin,
    system_features,
    users,
    websockets,
    worker_stats,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(superadmin.router)
api_router.include_router(dashboard.router)
api_router.include_router(users.router)
api_router.include_router(locations.router)
api_router.include_router(cameras.router)
api_router.include_router(ai_models.router)
api_router.include_router(model_registry.router)
api_router.include_router(pipelines.router)
api_router.include_router(worker_stats.router)
api_router.include_router(algorithms.router)
api_router.include_router(events.router)
api_router.include_router(settings.router)
api_router.include_router(ai_studio.router)
api_router.include_router(api_keys.router)
api_router.include_router(websockets.router)
api_router.include_router(drift_alerts.router)
api_router.include_router(model_types.router)
api_router.include_router(system_features.router)
api_router.include_router(enterprise.router)
