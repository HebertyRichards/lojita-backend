from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.category import Category
from repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Category)

    async def get_by_slug(self, slug: str) -> Category | None:
        result = await self._session.execute(
            select(Category).where(Category.slug == slug)
        )
        return result.scalar_one_or_none()
