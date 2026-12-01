from uuid import UUID

from backend.app.modules.listings.models.listings import Listing
from backend.app.modules.listings.repository.listing_repo import ListingRepo
from backend.app.modules.listings.schemas.request import ListingCreate
from backend.app.modules.listings.schemas.response import ListingResponse
from backend.app.modules.sellers.service.seller import SellerService


class ListingService:
    def __init__(self, listing_repo: ListingRepo, seller_service: SellerService):
        self._listing_repo = listing_repo
        self._seller_service = seller_service

    async def create(self, user_id: UUID, data: ListingCreate) -> ListingResponse:
        seller = await self._seller_service.get_seller(user_id=user_id)
        created = await self._listing_repo.create(
            listing=Listing(**data.model_dump(), seller_id=seller.id)
        )
        return created
