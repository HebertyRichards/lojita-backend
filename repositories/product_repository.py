import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models.product import Product
from repositories.base import BaseRepository


class ProductRepository(BaseRepository[Product]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, Product)

    async def list_products(
        self,
        page: int,
        limit: int,
        search: str | None = None,
        category_id: uuid.UUID | None = None,
        active_only: bool = True,
    ) -> tuple[list[Product], int]:
        query = select(Product).options(selectinload(Product.category))

        if active_only:
            query = query.where(Product.is_active.is_(True))

        if search:
            query = query.where(
                or_(
                    Product.name.ilike(f"%{search}%"),
                    Product.description.ilike(f"%{search}%"),
                )
            )

        if category_id:
            query = query.where(Product.category_id == category_id)

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self._session.execute(count_query)
        total = total_result.scalar_one()

        offset = (page - 1) * limit
        paginated = query.offset(offset).limit(limit)
        result = await self._session.execute(paginated)
        items = list(result.scalars().all())

        return items, total

    async def get_featured(self) -> list[Product]:
        result = await self._session.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.is_featured.is_(True), Product.is_active.is_(True))
            .limit(6)
        )
        return list(result.scalars().all())

    async def get_by_slug(self, slug: str) -> Product | None:
        result = await self._session.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.slug == slug)
        )
        return result.scalar_one_or_none()
