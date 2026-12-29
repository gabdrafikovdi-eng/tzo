from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Enum, ForeignKey, Numeric, Sequence, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.base import Base, TimestampMixin


class ListingStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class Marketplace(StrEnum):
    WILDBERRIES = "wildberries"
    OZON = "ozon"
    YANDEX_MARKET = "yandex_market"
    OTHER = "other"


article_seq = Sequence(name="listing_article_seq", start=1, increment=1)


class Listing(Base, TimestampMixin):
    __tablename__ = "listings"

    id: Mapped[UUID] = mapped_column(default=uuid4, primary_key=True)
    seller_id: Mapped[UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE")
    )
    # Информация о товаре
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)

    # Цена
    marketplace_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # discount_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default="100.00", server_default="100.00"
    )

    status: Mapped[ListingStatus] = mapped_column(
        Enum(
            ListingStatus,
            name="listing_status",
            native_enum=False,
            values_callable=lambda enum: [x.value for x in enum],
        )
    )
    article_public: Mapped[int] = mapped_column(
        BigInteger,
        article_seq,
        server_default=article_seq.next_value(),
        unique=True,
        index=True,
    )
    article_mp: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="Артикул товара на мп"
    )
    marketplace: Mapped[Marketplace] = mapped_column(
        Enum(
            Marketplace,
            name="marketplace",
            native_enum=False,
            values_callable=lambda enum: [x.value for x in enum],
        ),
        nullable=False,
    )
    # Квоты на количество доступных заказов
    total_quota: Mapped[int | None] = mapped_column(
        default=None, nullable=True, comment="None = без ограничений"
    )
    reserved_count: Mapped[int] = mapped_column(default=0, nullable=False)
    completed_count: Mapped[int] = mapped_column(default=0)
    search_queries: Mapped[list["SearchQueries"]] = relationship(
        back_populates="listing",
        cascade="all, delete-orphan",
    )
    terms: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Условия сделки, обязательное поле",
    )


class SearchQueries(Base, TimestampMixin):
    __tablename__ = "search_queries"
    id: Mapped[UUID] = mapped_column(default=uuid4, primary_key=True)
    listing_id: Mapped[UUID] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), unique=True
    )
    listing: Mapped["Listing"] = relationship(back_populates="search_queries")

    query_text: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True)
