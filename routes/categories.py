from fastapi import APIRouter, Depends, HTTPException, status
from helpers.dependencies import require_staff
from helpers.exceptions import AppException, ERROR_TYPE_MAP
from schemas.category import CategoryCreate, CategoryUpdate
from services.category_service import CategoryService

category_tag = {"name": "Categorias", "description": "CRUD de categorias de produtos."}
router = APIRouter(prefix="/categories", tags=[category_tag["name"]])


@router.get("/")
async def list_categories(service: CategoryService = Depends()):
    try:
        return await service.list_categories()
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.get("/{slug}")
async def get_category(slug: str, service: CategoryService = Depends()):
    try:
        return await service.get_by_slug(slug)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_category(
    data: CategoryCreate,
    service: CategoryService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.create_category(data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.put("/{slug}")
async def update_category(
    slug: str,
    data: CategoryUpdate,
    service: CategoryService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.update_category(slug, data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.delete("/{slug}")
async def delete_category(
    slug: str,
    service: CategoryService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.delete_category(slug)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)
