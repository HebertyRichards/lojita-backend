from fastapi import HTTPException, status

from database.cache import REDIS_KEYS, RedisCache
from repositories.category_repository import CategoryRepository
from schemas.category import CategoryCreate, CategoryResponse
from utils.slug import generate_slug


class CategoryService:
    def __init__(
        self,
        category_repo: CategoryRepository,
        cache: RedisCache | None,
    ) -> None:
        self._repo = category_repo
        self._cache = cache

    async def list_categories(self) -> list[CategoryResponse]:
        if self._cache is not None:
            cached = await self._cache.get_json(REDIS_KEYS["categories_list"])
            if cached is not None and isinstance(cached, list):
                return [CategoryResponse.model_validate(item) for item in cached]

        categories = await self._repo.list_all()
        result = [CategoryResponse.model_validate(c) for c in categories]

        if self._cache is not None:
            await self._cache.set_json(
                REDIS_KEYS["categories_list"],
                [r.model_dump(mode="json") for r in result],
            )

        return result

    async def create_category(self, data: CategoryCreate) -> CategoryResponse:
        slug = generate_slug(data.name)
        existing = await self._repo.get_by_slug(slug)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category with this name already exists",
            )

        category = await self._repo.create({"name": data.name, "slug": slug})

        if self._cache is not None:
            await self._cache.delete(REDIS_KEYS["categories_list"])

        return CategoryResponse.model_validate(category)

    async def delete_category(self, category_id: str) -> None:
        import uuid

        try:
            uid = uuid.UUID(category_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid category ID",
            ) from exc

        category = await self._repo.get_by_id(uid)
        if category is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Category not found"
            )

        await self._repo.delete(category)

        if self._cache is not None:
            await self._cache.delete(REDIS_KEYS["categories_list"])
