from uuid import UUID

from backend.app.modules.sellers.exceptions import (
    SellerCreatedError,
    SellerNotFoundError,
    SellerUpdatedError,
)
from backend.app.modules.sellers.models.seller import SellerStatus
from backend.app.modules.sellers.repository.seller_repo import SellerRepo
from backend.app.modules.sellers.schemas.response import SellerResponse


class SellerService:
    def __init__(self, seller_repo: SellerRepo):
        self._seller_repo = seller_repo

    async def create(self, user_id: UUID, description: str | None) -> SellerResponse:
        created = await self._seller_repo.create(
            user_id=user_id, description=description
        )
        if created:
            return SellerResponse(
                id=created.id,
                owner_user_id=created.owner_user_id,
                description=created.description,
            )

        raise SellerCreatedError()

    async def get_seller(self, user_id: UUID) -> SellerResponse:
        seller = await self._seller_repo.get(user_id=user_id)
        if seller:
            return SellerResponse.model_validate(seller)

        raise SellerNotFoundError()

    async def update(self, user_id: UUID, description: str | None) -> SellerResponse:
        seller = await self._seller_repo.update(
            user_id=user_id, description=description
        )
        if seller:
            return SellerResponse.model_validate(seller)
        raise SellerUpdatedError

    async def get_active_seller(
        self, user_id: UUID, seller_status: SellerStatus | None = SellerStatus.ACTIVE
    ):
        seller = self._seller_repo.get_active_seller(
            user_id=user_id, seller_status=seller_status
        )
        if seller:
            return SellerResponse.model_validate(seller)
        raise SellerNotFoundError(message="Не удалось найти активного Seller")
