from __future__ import annotations

import uuid

from fastapi import HTTPException, status

from database.cache import REDIS_KEYS, RedisCache
from repositories.category_repository import CategoryRepository
from repositories.product_repository import ProductRepository
from schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
)
from utils.slug import generate_slug


class ProductService:
    def __init__(
        self,
        product_repo: ProductRepository,
        category_repo: CategoryRepository,
        cache: RedisCache | None,
    ) -> None:
        self._product_repo = product_repo
        self._category_repo = category_repo
        self._cache = cache

    async def list_products(
        self,
        page: int,
        limit: int,
        search: str | None,
        category_id: uuid.UUID | None,
    ) -> ProductListResponse:
        cache_key = REDIS_KEYS["products_list"].format(
            page=page,
            limit=limit,
            search=search or "",
            category=str(category_id or ""),
        )

        if self._cache is not None:
            cached = await self._cache.get_json(cache_key)
            if cached is not None and isinstance(cached, dict):
                return ProductListResponse.model_validate(cached)

        items, total = await self._product_repo.list_products(
            page=page, limit=limit, search=search, category_id=category_id
        )
        has_next = (page * limit) < total
        result = ProductListResponse(
            items=[ProductResponse.model_validate(p) for p in items],
            total=total,
            page=page,
            limit=limit,
            has_next=has_next,
        )

        if self._cache is not None:
            await self._cache.set_json(cache_key, result.model_dump(mode="json"))

        return result

    async def get_featured_products(self) -> list[ProductResponse]:
        if self._cache is not None:
            cached = await self._cache.get_json(REDIS_KEYS["products_featured"])
            if cached is not None and isinstance(cached, list):
                return [ProductResponse.model_validate(item) for item in cached]

        products = await self._product_repo.get_featured()
        result = [ProductResponse.model_validate(p) for p in products]

        if self._cache is not None:
            await self._cache.set_json(
                REDIS_KEYS["products_featured"],
                [r.model_dump(mode="json") for r in result],
            )

        return result

    async def get_product_by_slug(self, slug: str) -> ProductResponse:
        cache_key = REDIS_KEYS["product_detail"].format(product_id=slug)

        if self._cache is not None:
            cached = await self._cache.get_json(cache_key)
            if cached is not None and isinstance(cached, dict):
                return ProductResponse.model_validate(cached)

        product = await self._product_repo.get_by_slug(slug)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )

        result = ProductResponse.model_validate(product)

        if self._cache is not None:
            await self._cache.set_json(cache_key, result.model_dump(mode="json"))

        return result

    async def create_product(self, data: ProductCreate) -> ProductResponse:
        category = await self._category_repo.get_by_id(data.category_id)
        if category is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
            )

        slug = generate_slug(data.name)
        existing = await self._product_repo.get_by_slug(slug)
        if existing is not None:
            slug = f"{slug}-{uuid.uuid4().hex[:6]}"

        product = await self._product_repo.create(
            {
                "name": data.name,
                "slug": slug,
                "description": data.description,
                "price": data.price,
                "stock": data.stock,
                "image_url": data.image_url,
                "is_featured": data.is_featured,
                "category_id": data.category_id,
            }
        )

        await self._invalidate_product_caches()
        return ProductResponse.model_validate(product)

    async def update_product(
        self, product_id: uuid.UUID, data: ProductUpdate
    ) -> ProductResponse:
        product = await self._product_repo.get_by_id(product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )

        update_data = data.model_dump(exclude_none=True)
        if "name" in update_data:
            update_data["slug"] = generate_slug(update_data["name"])

        updated = await self._product_repo.update(product, update_data)
        await self._invalidate_product_caches()
        return ProductResponse.model_validate(updated)

    async def delete_product(self, product_id: uuid.UUID) -> None:
        product = await self._product_repo.get_by_id(product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )
        await self._product_repo.delete(product)
        await self._invalidate_product_caches()

    async def _invalidate_product_caches(self) -> None:
        if self._cache is None:
            return
        await self._cache.delete(REDIS_KEYS["products_featured"])
        await self._cache.delete_pattern("products:list:*")
