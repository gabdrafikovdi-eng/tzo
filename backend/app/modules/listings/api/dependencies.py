from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.session import get_async_session
from backend.app.modules.listings.repository.listing_repo import ListingRepo
from backend.app.modules.listings.service.listing_service import ListingService
from backend.app.modules.sellers.api.dependencies import get_seller_service
from backend.app.modules.sellers.service.seller import SellerService


def get_listing_repo(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ListingRepo:
    return ListingRepo(session=session)


def get_listing_service(
    listing_repo: Annotated[ListingRepo, Depends(get_listing_repo)],
    seller_service: Annotated[SellerService, Depends(get_seller_service)],
) -> ListingService:
    return ListingService(listing_repo=listing_repo, seller_service=seller_service)
