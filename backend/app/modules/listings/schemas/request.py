from decimal import Decimal

from pydantic import BaseModel, Field

from backend.app.modules.listings.models.listings import ListingStatus


class ListingCreate(BaseModel):
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=10, max_length=1000)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    discount_percent: Decimal = Field(
        default=Decimal("100.00"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    status: ListingStatus = ListingStatus.ACTIVE
    telegram_link: str | None = None
    max_link: str | None = None
    deal_terms: list[str] = Field(default_factory=list)


class ListingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=100)
    description: str | None = Field(default=None, min_length=10, max_length=1000)
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)

    discount_price: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    discount_percent: Decimal | None = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    status: ListingStatus | None = Field(default=None)
    telegram_link: str | None = None
    max_link: str | None = None
    deal_terms: list[str] = Field(default_factory=list)
