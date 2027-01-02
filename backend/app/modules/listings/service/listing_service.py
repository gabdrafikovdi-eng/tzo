from uuid import UUID

from backend.app.modules.listings.exceptions import (
    ListingAccessDeniedError,
    ListingNotFoundError,
)
from backend.app.modules.listings.models.listings import (
    Listing,
    ListingStatus,
    Marketplace,
    SearchQueries,
)
from backend.app.modules.listings.repository.listing_repo import ListingRepo
from backend.app.modules.listings.schemas.request import (
    ListingCreateRequest,
    ListingUpdateRequest,
)
from backend.app.modules.listings.schemas.response import (
    ListingListPrivateResponse,
    ListingListPublicResponse,
    ListingPrivateResponse,
    ListingPublicResponse,
)
from backend.app.modules.sellers.service.seller import SellerService


class ListingService:
    def __init__(self, listing_repo: ListingRepo, seller_service: SellerService):
        self._listing_repo = listing_repo
        self._seller_service = seller_service

    async def create(self, user_id: UUID, data: ListingCreateRequest):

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
        return ListingPrivateResponse.model_validate(created)

    async def update(self, user_id: UUID, listing_id: UUID, data: ListingUpdateRequest):
        seller = await self._seller_service.get_active_seller(user_id=user_id)

        listing_entity = await self._listing_repo.get_listing_with_queries(
            listing_id=listing_id
        )
        if listing_entity is None:
            raise ListingNotFoundError()
        elif listing_entity.seller_id != seller.id:
            raise ListingAccessDeniedError()

        update_data = data.model_dump(exclude_unset=True, exclude={"terms"})

        if not update_data:
            raise ListingNotFoundError()

        for field, value in update_data.items():
            setattr(listing_entity, field, value)

        if data.terms is not None:
            listing_entity.terms = data.terms.model_dump(mode="json")

        updated_listing = await self._listing_repo.update(listing=listing_entity)

        return ListingPrivateResponse.model_validate(updated_listing)

    async def get_listings_by_seller(
        self, user_id: UUID, limit: int, offset: int, status: ListingStatus | None
    ) -> ListingListPrivateResponse:
        seller = await self._seller_service.get_seller(user_id=user_id)

        listings, total = await self._listing_repo.get_listings_by_seller(
            seller_id=seller.id, limit=limit, offset=offset, status=status
        )
        return ListingListPrivateResponse(
            items=[ListingPrivateResponse.model_validate(x) for x in listings],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_listings(
        self,
        status: ListingStatus,
        limit: int,
        offset: int,
        marketplace: list[Marketplace] | None = None,
    ):

        listings, total = await self._listing_repo.get_listings(
            offset=offset,
            limit=limit,
            status=status,
            marketplace=marketplace,
        )
        return ListingListPublicResponse(
            items=[ListingPublicResponse.model_validate(x) for x in listings],
            total=total,
            offset=offset,
            limit=limit,
        )

    async def get_listing_private(
        self, user_id: UUID, listing_id: UUID
    ) -> ListingPrivateResponse:
        seller = await self._seller_service.get_active_seller(user_id=user_id)

        listing = await self._listing_repo.get_listing_with_queries(
            listing_id=listing_id
        )
        if listing is None:
            raise ListingNotFoundError()
        if listing.seller_id != seller.id:
            raise ListingAccessDeniedError()

        return ListingPrivateResponse.model_validate(listing)

    async def get_listing_public(self, listing_id: UUID) -> ListingPublicResponse:
        listing = await self._listing_repo.get_listing(listing_id=listing_id)

        if listing is None:
            raise ListingNotFoundError()

        if listing.status in [ListingStatus.ARCHIVED, ListingStatus.DRAFT]:
            raise ListingNotFoundError()

        return ListingPublicResponse.model_validate(listing)
