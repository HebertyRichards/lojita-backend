import uuid

from fastapi import APIRouter, Depends, Query

from dependencies import get_product_service, require_admin
from models.user import User
from schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
)
from services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/featured", response_model=list[ProductResponse])
async def get_featured(
    product_service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await product_service.get_featured_products()


@router.get("/", response_model=ProductListResponse)
async def list_products(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    product_service: ProductService = Depends(get_product_service),
) -> ProductListResponse:
    return await product_service.list_products(
        page=page, limit=limit, search=search, category_id=category_id
    )


@router.get("/{slug}", response_model=ProductResponse)
async def get_product(
    slug: str,
    product_service: ProductService = Depends(get_product_service),
) -> ProductResponse:
    return await product_service.get_product_by_slug(slug)


@router.post("/", response_model=ProductResponse, status_code=201)
async def create_product(
    data: ProductCreate,
    product_service: ProductService = Depends(get_product_service),
    _admin: User = Depends(require_admin),
) -> ProductResponse:
    return await product_service.create_product(data)


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: uuid.UUID,
    data: ProductUpdate,
    product_service: ProductService = Depends(get_product_service),
    _admin: User = Depends(require_admin),
) -> ProductResponse:
    return await product_service.update_product(product_id, data)


@router.delete("/{product_id}", status_code=204)
async def delete_product(
    product_id: uuid.UUID,
    product_service: ProductService = Depends(get_product_service),
    _admin: User = Depends(require_admin),
) -> None:
    await product_service.delete_product(product_id)
