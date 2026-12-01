from typing import Annotated

from fastapi import APIRouter, Depends, status

from backend.app.modules.auth.api.dependencies import get_current_user
from backend.app.modules.user.api.dependencies import get_user_service
from backend.app.modules.user.schemas.request import UserUpdate
from backend.app.modules.user.schemas.response import UserResponse
from backend.app.modules.user.service.user_service import UserService

user_router = APIRouter(prefix="/user", tags=["User"])


@user_router.get(
    path="/me", response_model=UserResponse, status_code=status.HTTP_200_OK
)
async def get_me(
    user: Annotated[UserResponse, Depends(get_current_user)],
) -> UserResponse:
    return user


@user_router.patch(
    path="/me", response_model=UserResponse, status_code=status.HTTP_200_OK
)
async def update_user(
    data: UserUpdate,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = await user_service.update_user(user_id=current_user.id, name=data.name)
    return UserResponse(id=user.id, name=user.name, is_active=user.is_active)


@user_router.delete(path="/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> None:
    await user_service.delete(user_id=current_user.id)
