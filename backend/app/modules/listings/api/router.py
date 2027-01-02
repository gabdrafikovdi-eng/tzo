from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from backend.app.modules.listings.api.dependencies import get_listing_service
from backend.app.modules.listings.models.listings import ListingStatus, Marketplace
from backend.app.modules.listings.schemas.response import (
    ListingListPublicResponse,
    ListingPublicResponse,
)
from backend.app.modules.listings.service.listing_service import ListingService

router = APIRouter(prefix="/listings", tags=["Listing"])


@router.get(
    path="", response_model=ListingListPublicResponse, status_code=status.HTTP_200_OK
)
async def get_active_listings_public(
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    marketplace: Annotated[list[Marketplace], Query(default=None)] | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ListingListPublicResponse:
    return await _listing_service.get_listings(
        status=ListingStatus.ACTIVE, limit=limit, offset=offset, marketplace=marketplace
    )


@router.get(
    path="/{listing_id}",
    response_model=ListingPublicResponse,
    status_code=status.HTTP_200_OK,
)
async def get_listing(
    listing_id: UUID,
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
) -> ListingPublicResponse:
    return await _listing_service.get_listing_public(listing_id=listing_id)
