from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from backend.app.modules.auth.api.dependencies import get_current_user
from backend.app.modules.listings.api.dependencies import get_listing_service
from backend.app.modules.listings.models.listings import ListingStatus
from backend.app.modules.listings.schemas.request import (
    ListingCreateRequest,
    ListingUpdateRequest,
)
from backend.app.modules.listings.schemas.response import (
    ListingListResponse,
    ListingPrivateResponse,
    ListingPublicDetail,
    ListingPublicListResponse,
)
from backend.app.modules.listings.service.listing_service import ListingService
from backend.app.modules.user.schemas.response import UserResponse

router = APIRouter(prefix="/listings", tags=["Listing"])


@router.post(
    path="", response_model=ListingPrivateResponse, status_code=status.HTTP_201_CREATED
)
async def create_listing(
    data: ListingCreateRequest,
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> ListingPrivateResponse:
    return await _listing_service.create(user_id=current_user.id, data=data)


@router.patch(
    path="/{listing_id}",
    response_model=ListingPrivateResponse,
    status_code=status.HTTP_200_OK,
)
async def update_listing(
    listing_id: UUID,
    update_data: ListingUpdateRequest,
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> ListingPrivateResponse:
    return await _listing_service.update(
        user_id=current_user.id, listing_id=listing_id, data=update_data
    )


@router.get(
    path="/me", response_model=ListingListResponse, status_code=status.HTTP_200_OK
)
async def get_listings_by_seller(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Annotated[ListingStatus | None, Query()] = None,
) -> ListingListResponse:
    return await _listing_service.get_listings_by_seller(
        user_id=current_user.id, limit=limit, offset=offset, status=status
    )


@router.get(
    path="/{listing_id}",
    response_model=ListingPublicDetail,
    status_code=status.HTTP_200_OK,
)
async def get_listing(
    listing_id: UUID,
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
) -> ListingPublicDetail:
    return await _listing_service.get_listing_by_id(listing_id=listing_id)


@router.get(
    path="", response_model=ListingPublicListResponse, status_code=status.HTTP_200_OK
)
async def get_active_listings(
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await _listing_service.get_listings(
        status=ListingStatus.ACTIVE, limit=limit, offset=offset
    )
