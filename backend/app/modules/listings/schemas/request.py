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


class DealTerms(BaseModel):
    search_queries: list[str] = Field(
        min_length=1,
        description="Список ключевых запросов для поиска товара на мп",
    )
    behavior_instructions
    prepayment_required
    cart_hold_hours
    require_search_screenshot
    require_cart_screenshot
    require_pickup_receipt
    review_mode
    review_text
    payout_condition
    cashback_amount
    currency
