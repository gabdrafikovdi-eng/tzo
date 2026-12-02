from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.listings.models.listings import Listing


class ListingRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, listing: Listing) -> Listing:
        self._session.add(listing)
        await self._session.flush()
        return listing

    async def update(
        self, seller_id: UUID, listing_id: UUID, data: dict
    ) -> Listing | None:
        stmt = (
            update(Listing)
            .where(Listing.id == listing_id, Listing.seller_id == seller_id)
            .values(**data)
            .returning(Listing)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
