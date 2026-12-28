from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.listings.models.listings import Listing, ListingStatus


class ListingRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, listing: Listing) -> Listing:
        self._session.add(listing)
        await self._session.flush()
        return listing

    async def update(
        self, seller_id: UUID, listing_id: UUID, data: dict[str, Any]
    ) -> Listing | None:
        stmt = (
            update(Listing)
            .where(Listing.id == listing_id, Listing.seller_id == seller_id)
            .values(**data)
            .returning(Listing)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_listings_by_seller(
        self,
        seller_id: UUID,
        limit: int,
        offset: int,
        status: ListingStatus | None = None,
    ) -> tuple[list[Listing], int]:
        filters = [Listing.seller_id == seller_id]

        if status is not None:
            filters.append(Listing.status == status)

        count_stmt = select(func.count()).select_from(Listing).where(*filters)

        total = (await self._session.execute(count_stmt)).scalar_one()

        stmt = (
            select(Listing)
            .where(*filters)
            .order_by(Listing.created_at.desc(), Listing.id.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await self._session.execute(stmt)

        return list(result.scalars().all()), total or 0

    async def get_listing(self, listing_id: UUID) -> Listing | None:
        stmt = select(Listing).where(Listing.id == listing_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_listings(
        self, offset: int, limit: int, status: ListingStatus | None = None
    ) -> tuple[list[Listing], int]:
        filters = []
        if status is not None:
            filters.append(Listing.status == status)
        count_stmt = select(func.count()).select_from(Listing).where(*filters)
        total = (await self._session.execute(count_stmt)).scalar_one()

        stmt = (
            select(Listing)
            .where(*filters)
            .order_by(Listing.created_at.desc(), Listing.article_public.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total or 0
