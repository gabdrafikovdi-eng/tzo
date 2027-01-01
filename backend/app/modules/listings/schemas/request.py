from decimal import Decimal
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.modules.listings.models.listings import ListingStatus, Marketplace

# class ListingCreate(BaseModel):
#     title: str = Field(min_length=3, max_length=100)
#     description: str = Field(min_length=10, max_length=1000)
#     price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
#     discount_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
#     discount_percent: Decimal = Field(
#         default=Decimal("100.00"), ge=0, le=100, max_digits=5, decimal_places=2
#     )
#     status: ListingStatus = ListingStatus.ACTIVE
#     telegram_link: str | None = None
#     max_link: str | None = None
#     deal_terms: list[str] = Field(default_factory=list)


# class ListingUpdate(BaseModel):
#     title: str | None = Field(default=None, min_length=3, max_length=100)
#     description: str | None = Field(default=None, min_length=10, max_length=1000)
#     price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)

#     discount_price: Decimal | None = Field(
#         default=None, gt=0, max_digits=10, decimal_places=2
#     )
#     discount_percent: Decimal | None = Field(
#         default=None, ge=0, le=100, max_digits=5, decimal_places=2
#     )
#     status: ListingStatus | None = Field(default=None)
#     telegram_link: str | None = None
#     max_link: str | None = None
#     deal_terms: list[str] = Field(default_factory=list)


class SearchQueriesCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    query_text: str = Field(min_length=3, max_length=150, description="Ключевой запрос")
    is_active: bool = Field(default=True)

    @field_validator("query_text", mode="before")
    @classmethod
    def normalize_quey(cls, v: Any):
        if isinstance(v, str):
            return v.strip().lower()
        return v


def validate_unique_orders(steps: list["DealTermStep"]) -> list["DealTermStep"]:
    orders = [s.order for s in steps]
    if len(orders) != len(set(orders)):
        raise ValueError("Порядковые номера шагов не должны повторяться")
    return steps


StrictSteps = Annotated[
    list["DealTermStep"],
    Field(min_length=1, max_length=50),
    AfterValidator(validate_unique_orders),
]


class DealTermStep(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    order: int = Field(ge=1, le=50, description="Порядковый номер шага")
    instruction: str = Field(min_length=5, max_length=300, description="Текст условия")

    @field_validator("instruction", mode="before")
    @classmethod
    def cleaned_instruction(cls, v: Any):

        if isinstance(v, str):
            return v.strip()


class DealTermsPayload(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    schema_version: int = Field(default=1, ge=1)
    steps: StrictSteps

    @model_validator(mode="after")
    def validator_contiguous_order(self) -> "DealTermsPayload":
        expected = list(range(1, len(self.steps) + 1))
        actual_sorted = sorted(step.order for step in self.steps)
        if actual_sorted != expected:
            raise ValueError("Шаги должны быть пронумерованы подряд от 1 до N")
        return self


class ListingCreateRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str = Field(min_length=5, max_length=100)
    description: str = Field(min_length=10, max_length=1000)

    marketplace_price: Decimal = Field(
        gt=0, max_digits=10, decimal_places=2, description="Цена на маркетплейс"
    )
    cashback_percent: Decimal = Field(
        gt=0, le=100, max_digits=5, decimal_places=2, description="Процент скидки"
    )
    status: ListingStatus = ListingStatus.ACTIVE

    article_mp: str = Field(
        min_length=1, max_length=100, description="Артикул товара на МП"
    )
    marketplace: Marketplace
    total_quota: int | None = Field(
        default=None, le=500, description="None = без ограничений"
    )
    search_queries: list[SearchQueriesCreate] = Field(min_length=1)
    terms: DealTermsPayload


class ListingUpdateRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str | None = Field(default=None, min_length=5, max_length=100)
    description: str | None = Field(default=None, min_length=10, max_length=1000)

    marketplace_price: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
        description="Цена на маркетплейс",
    )
    cashback_percent: Decimal | None = Field(
        default=None,
        gt=0,
        le=100,
        max_digits=5,
        decimal_places=2,
        description="Процент скидки",
    )
    status: ListingStatus | None = Field(default=None)

    article_mp: str | None = Field(
        default=None, min_length=1, max_length=100, description="Артикул товара на МП"
    )
    marketplace: Marketplace | None = Field(default=None)
    total_quota: int | None = Field(
        default=None, le=500, description="None = без ограничений"
    )
    terms: DealTermsPayload | None
