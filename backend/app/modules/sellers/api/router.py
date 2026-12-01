from typing import Annotated

from fastapi import APIRouter, Depends, status

from backend.app.modules.auth.api.dependencies import get_current_user
from backend.app.modules.sellers.api.dependencies import get_seller_service
from backend.app.modules.sellers.schemas.request import (
    CreateSellerRequest,
    UpdateSellerRequest,
)
from backend.app.modules.sellers.schemas.response import SellerResponse
from backend.app.modules.sellers.service.seller import SellerService
from backend.app.modules.user.schemas.response import UserResponse

seller_router = APIRouter(prefix="/sellers")


@seller_router.post(
    "", response_model=SellerResponse, status_code=status.HTTP_201_CREATED
)
async def create_seller(
    data: CreateSellerRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    _seller_service: Annotated[SellerService, Depends(get_seller_service)],
):
    seller = await _seller_service.create(
        user_id=current_user.id, description=data.description
    )
    return seller


@seller_router.get("/me", response_model=SellerResponse, status_code=status.HTTP_200_OK)
async def get_seller(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    _seller_service: Annotated[SellerService, Depends(get_seller_service)],
) -> SellerResponse:
    return await _seller_service.get_seller(user_id=current_user.id)


@seller_router.patch(
    "/me", response_model=SellerResponse, status_code=status.HTTP_200_OK
)
async def update_seller(
    data: UpdateSellerRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    _seller_service: Annotated[SellerService, Depends(get_seller_service)],
) -> SellerResponse:
    return await _seller_service.update(
        user_id=current_user.id, description=data.description
    )
