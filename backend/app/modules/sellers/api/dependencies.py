from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.session import get_async_session
from backend.app.modules.sellers.repository.seller_repo import SellerRepo
from backend.app.modules.sellers.service.seller import SellerService


def get_seller_repo(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> SellerRepo:
    return SellerRepo(session=session)


def get_seller_service(
    seller_repo: Annotated[SellerRepo, Depends(get_seller_repo)],
) -> SellerService:
    return SellerService(seller_repo=seller_repo)
