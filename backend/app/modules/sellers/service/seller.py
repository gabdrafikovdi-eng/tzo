from uuid import UUID

from app.modules.sellers.schemas.request import CreateSellerRequest, UpdateSellerRequest

from backend.app.modules.sellers.exceptions import (
    SellerAlreadyExistsError,
    SellerNotFoundError,
    SellerUpdatedError,
)
from backend.app.modules.sellers.models.seller import SellerStatus
from backend.app.modules.sellers.repository.seller_repo import SellerRepo
from backend.app.modules.sellers.schemas.response import SellerResponse


class SellerService:
    def __init__(self, seller_repo: SellerRepo):
        self._seller_repo = seller_repo

    async def create(self, user_id: UUID, data: CreateSellerRequest) -> SellerResponse:

        created = await self._seller_repo.create(user_id=user_id, **data.model_dump())

        if created is None:
            raise SellerAlreadyExistsError()

        return SellerResponse(
            id=created.id,
            owner_user_id=created.owner_user_id,
            description=created.description,
            brand_name=created.brand_name,
        )

    async def get_seller(self, user_id: UUID) -> SellerResponse:
        seller = await self._seller_repo.get(user_id=user_id)
        if seller:
            return SellerResponse.model_validate(seller)

        raise SellerNotFoundError()

    async def update(self, user_id: UUID, data: UpdateSellerRequest) -> SellerResponse:
        fields = data.model_dump(exclude_unset=True)

        seller = await self._seller_repo.update(user_id=user_id, **fields)
        if seller:
            return SellerResponse.model_validate(seller)
        raise SellerUpdatedError

    async def get_active_seller(
        self, user_id: UUID, seller_status: SellerStatus | None = SellerStatus.ACTIVE
    ):
        seller = await self._seller_repo.get_active_seller(user_id=user_id)
        if seller:
            return SellerResponse.model_validate(seller)
        raise SellerNotFoundError(message="Не удалось найти активного Seller")
