from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.modules.listings.models.listings import (
    Listing,
    ListingStatus,
    Marketplace,
)


class ListingRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, listing: Listing) -> Listing:
        self._session.add(listing)
        await self._session.flush()
        return listing

    async def update(self, listing: Listing) -> Listing:
        await self._session.refresh(listing)
        return listing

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
            .options(selectinload(Listing.search_queries))
        )

        result = await self._session.execute(stmt)

        return list(result.scalars().all()), total or 0

    async def get_listing_with_queries(self, listing_id: UUID) -> Listing | None:
        stmt = (
            select(Listing)
            .options(selectinload(Listing.search_queries))
            .where(Listing.id == listing_id)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_listings(
        self,
        offset: int,
        limit: int,
        status: ListingStatus | None = None,
        marketplace: list[Marketplace] | None = None,
    ) -> tuple[list[Listing], int]:
        filters = []
        if status is not None:
            filters.append(Listing.status == status)
        if marketplace is not None and marketplace:
            filters.append(Listing.marketplace.in_(marketplace))

        filters.append(
            or_(
                Listing.total_quota.is_(None),  # Безлимитные всегда доступны
                (
                    Listing.total_quota
                    - (Listing.reserved_count + Listing.completed_count)
                )
                > 0,
            )
        )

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

    async def get_listing(
        self,
        listing_id: UUID,
    ) -> Listing | None:
        stmt = select(Listing).where(Listing.id == listing_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
