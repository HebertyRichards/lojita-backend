from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from helpers.dependencies import require_staff
from helpers.exceptions import AppException, ERROR_TYPE_MAP
from schemas.product import ProductCreate, ProductUpdate, ProductQueryParams
from services.product_service import ProductService
from typing import Optional

_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif"}
_MAX_RAW_BYTES = 15 * 1024 * 1024  # 15 MB

product_tag = {"name": "Produtos", "description": "CRUD de produtos."}
router = APIRouter(prefix="/products", tags=[product_tag["name"]])


@router.get("/")
async def list_products(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = Query(default=None),
    category_id: Optional[str] = Query(default=None),
    service: ProductService = Depends(),
):
    params = ProductQueryParams(page=page, limit=limit, search=search, category_id=category_id)
    try:
        return await service.list_products(params)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.get("/{slug}")
async def get_product(slug: str, service: ProductService = Depends()):
    try:
        return await service.get_by_slug(slug)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    service: ProductService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.create_product(data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.put("/{slug}")
async def update_product(
    slug: str,
    data: ProductUpdate,
    service: ProductService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.update_product(slug, data)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.post("/{slug}/image")
async def upload_product_image(
    slug: str,
    file: UploadFile = File(...),
    _staff: dict = Depends(require_staff),
    service: ProductService = Depends(),
):
    if file.content_type not in _ALLOWED_MIME:
        raise HTTPException(status_code=400, detail="Tipo não suportado. Use JPEG, PNG, WebP ou GIF.")
    raw = await file.read()
    if len(raw) > _MAX_RAW_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo muito grande. Máximo: 15 MB.")
    try:
        return await service.upload_image(slug, raw)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


@router.delete("/{slug}")
async def delete_product(
    slug: str,
    service: ProductService = Depends(),
    _admin: dict = Depends(require_staff),
):
    try:
        return await service.delete_product(slug)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)
