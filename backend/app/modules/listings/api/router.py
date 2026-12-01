from typing import Annotated

from fastapi import APIRouter, Depends, status

from backend.app.modules.auth.api.dependencies import get_current_user
from backend.app.modules.listings.api.dependencies import get_listing_service
from backend.app.modules.listings.schemas.request import ListingCreate
from backend.app.modules.listings.schemas.response import ListingResponse
from backend.app.modules.listings.service.listing_service import ListingService
from backend.app.modules.user.schemas.response import UserResponse

listing_router = APIRouter(prefix="/listings")


@listing_router.post(
    path="", response_class=ListingResponse, status_code=status.HTTP_201_CREATED
)
async def create_listing(
    data: ListingCreate,
    _listing_service: Annotated[ListingService, Depends(get_listing_service)],
    current_user: Annotated[UserResponse, Depends(get_current_user)],
) -> ListingResponse:
    return await _listing_service.create(user_id=current_user.id)

@listing_router.get(path="/me{}")