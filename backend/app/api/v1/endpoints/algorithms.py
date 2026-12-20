from fastapi import APIRouter, Depends, Query
from fastapi_cache.decorator import cache

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User
from app.schemas.algorithm_schema import (
    AlgorithmCreate,
    AlgorithmResponse,
    AlgorithmUpdate,
)
from app.services import algorithm_service

router = APIRouter(prefix="/algorithms", tags=["Algorithms"])


@router.get("", response_model=list[AlgorithmResponse])
@cache(expire=3600)
async def list_algorithms(
    db: DBSession,
    current_user: CurrentUser,
    category: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
):
    rows = await algorithm_service.list_algorithms(db, category, is_active, search)
    return [algorithm_service.algorithm_to_response(row) for row in rows]


@router.get("/categories")
@cache(expire=3600)
async def list_categories(db: DBSession, current_user: CurrentUser):
    return await algorithm_service.list_categories(db)


@router.get("/{code}", response_model=AlgorithmResponse)
async def get_algorithm(code: str, db: DBSession, current_user: CurrentUser):
    row = await algorithm_service.get_algorithm(db, code)
    return algorithm_service.algorithm_to_response(row)


@router.post("", response_model=AlgorithmResponse, status_code=201)
async def create_algorithm(
    data: AlgorithmCreate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    row = await algorithm_service.create_algorithm(db, data)
    return algorithm_service.algorithm_to_response(row)


@router.put("/{code}", response_model=AlgorithmResponse)
async def update_algorithm(
    code: str,
    data: AlgorithmUpdate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    row = await algorithm_service.update_algorithm(db, code, data)
    return algorithm_service.algorithm_to_response(row)
