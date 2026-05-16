from fastapi import APIRouter, Depends

from dependencies import get_category_service, require_admin
from models.user import User
from schemas.category import CategoryCreate, CategoryResponse
from services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("/", response_model=list[CategoryResponse])
async def list_categories(
    category_service: CategoryService = Depends(get_category_service),
) -> list[CategoryResponse]:
    return await category_service.list_categories()


@router.post("/", response_model=CategoryResponse, status_code=201)
async def create_category(
    data: CategoryCreate,
    category_service: CategoryService = Depends(get_category_service),
    _admin: User = Depends(require_admin),
) -> CategoryResponse:
    return await category_service.create_category(data)


@router.delete("/{category_id}", status_code=204)
async def delete_category(
    category_id: str,
    category_service: CategoryService = Depends(get_category_service),
    _admin: User = Depends(require_admin),
) -> None:
    await category_service.delete_category(category_id)
