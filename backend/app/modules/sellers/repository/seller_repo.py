from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.sellers.models.seller import Seller, SellerStatus


class SellerRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(
        self, user_id: UUID, description: str | None, brand_name: str
    ) -> Seller | None:

        stmt = (
            pg_insert(Seller)
            .values(
                owner_user_id=user_id,
                status=SellerStatus.ACTIVE,
                description=description,
                brand_name=brand_name,
            )
            .on_conflict_do_nothing(index_elements=["owner_user_id"])
            .returning(Seller)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(self, user_id: UUID, **kwargs: str | None) -> Seller | None:
        stmt = (
            update(Seller)
            .where(Seller.owner_user_id == user_id)
            .values(**kwargs)
            .returning(Seller)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get(self, user_id: UUID) -> Seller | None:
        stmt = select(Seller).where(Seller.owner_user_id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_seller(self, user_id: UUID) -> Seller | None:
        stmt = select(Seller).where(
            Seller.owner_user_id == user_id, Seller.status == SellerStatus.ACTIVE
        )

        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
