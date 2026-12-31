from uuid import UUID

from backend.app.modules.listings.exceptions import (
    EmptyUpdateDataError,
    ListingAccessDeniedError,
    ListingNotFoundError,
)
from backend.app.modules.listings.models.listings import (
    Listing,
    ListingStatus,
    SearchQueries,
)
from backend.app.modules.listings.repository.listing_repo import ListingRepo
from backend.app.modules.listings.schemas.request import (
    ListingCreateRequest,
    ListingUpdate,
)
from backend.app.modules.listings.schemas.response import (
    ListingDetail,
    ListingItem,
    ListingListResponse,
    ListingPublicDetail,
    ListingPublicItem,
    ListingPublicListResponse,
)
from backend.app.modules.sellers.service.seller import SellerService


class ListingService:
    def __init__(self, listing_repo: ListingRepo, seller_service: SellerService):
        self._listing_repo = listing_repo
        self._seller_service = seller_service

    async def create(self, user_id: UUID, data: ListingCreateRequest):
        # seller = await self._seller_service.get_active_seller(user_id=user_id)
        # created = await self._listing_repo.create(
        #     listing=Listing(**data.model_dump(), seller_id=seller.id)
        # )
        # return ListingDetail.model_validate(created)
        seller = await self._seller_service.get_active_seller(user_id=user_id)

        listing_data = data.model_dump(
            exclude={"search_queries", "terms"}, mode="python"
        )
        listing = Listing(
            seller_id=seller.id,
            terms=data.terms.model_dump(mode="json"),
            search_queries=[
                SearchQueries(**item.model_dump()) for item in data.search_queries
            ],
            **listing_data,
        )

        created = await self._listing_repo.create(listing=listing)

    async def update(self, user_id: UUID, listing_id: UUID, listing: ListingUpdate):
        seller = await self._seller_service.get_active_seller(user_id=user_id)

        listing_entity = await self._listing_repo.get_listing(listing_id=listing_id)
        if listing_entity is None:
            raise ListingNotFoundError()
        elif listing_entity.seller_id != seller.id:
            raise ListingAccessDeniedError()

        update_data = listing.model_dump(exclude_unset=True)
        if not update_data:
            raise EmptyUpdateDataError()

        updated_listing = await self._listing_repo.update(
            seller_id=seller.id,
            listing_id=listing_id,
            data=update_data,
        )

        if updated_listing is None:
            raise ListingNotFoundError()

        return ListingDetail.model_validate(updated_listing)

    async def get_listings_by_seller(
        self, user_id: UUID, limit: int, offset: int, status: ListingStatus | None
    ) -> ListingListResponse:
        seller = await self._seller_service.get_seller(user_id=user_id)

        listings, total = await self._listing_repo.get_listings_by_seller(
            seller_id=seller.id, limit=limit, offset=offset, status=status
        )

        return ListingListResponse(
            items=[ListingItem.model_validate(x) for x in listings],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_listings(self, status: ListingStatus, limit: int, offset: int):
        listings, total = await self._listing_repo.get_listings(
            offset=offset, limit=limit, status=status
        )
        return ListingPublicListResponse(
            items=[ListingPublicItem.model_validate(x) for x in listings],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_listing_by_id(self, listing_id: UUID) -> ListingPublicDetail:
        listing_entity = await self._listing_repo.get_listing(listing_id=listing_id)
        if listing_entity is None:
            raise ListingNotFoundError()

        return ListingPublicDetail.model_validate(listing_entity)
