from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.listings.models.listings import ListingStatus


class ListingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seller_id: UUID
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=10, max_length=1000)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_percent: Decimal = Field(
        default=Decimal("100.00"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    status: ListingStatus
    telegram_link: str | None = None
    max_link: str | None = None
    deal_terms: dict[str, Any] = Field(default_factory=dict)
    article_public: int


class ListingListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[ListingResponse]
    total: int
    limit: int
    offset: int


class ListingPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seller_id: UUID
    title: str = Field(min_length=3, max_length=100)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_percent: Decimal = Field(
        default=Decimal("100.00"), ge=0, le=100, max_digits=5, decimal_places=2
    )


class ListingPublicListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[ListingPublicResponse]
    total: int
    limit: int
    offset: int
