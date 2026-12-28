from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.listings.models.listings import ListingStatus


class ListingBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seller_id: UUID
    title: str = Field(min_length=3, max_length=100)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_price: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    discount_percent: Decimal = Field(
        default=Decimal("100.00"), ge=0, le=100, max_digits=5, decimal_places=2
    )


class ListingItem(ListingBase):
    status: ListingStatus


class ListingDetail(ListingItem):
    description: str = Field(min_length=10, max_length=1000)
    telegram_link: str | None = None
    max_link: str | None = None
    deal_terms: dict[str, Any] = Field(default_factory=dict)
    article_public: int


class ListingPublicItem(ListingBase):
    pass


class ListingPublicDetail(ListingPublicItem):
    description: str = Field(min_length=10, max_length=1000)
    telegram_link: str | None = None
    max_link: str | None = None
    deal_terms: dict[str, Any] = Field(default_factory=dict)
    article_public: int


class ListingListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[ListingItem]
    total: int
    limit: int
    offset: int


class ListingPublicListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[ListingPublicItem]
    total: int
    limit: int
    offset: int
