from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.listings.models.listings import Listing


class ListingRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, listing: Listing) -> Listing:
        self._session.add(listing)
        await self._session.flush()
        return listing

    async def get_listings(self, seller_id: UUID):
        stmt = as