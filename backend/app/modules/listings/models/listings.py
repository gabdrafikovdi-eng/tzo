from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, BigInteger, Enum, ForeignKey, Numeric, Sequence, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.base import Base, TimestampMixin


class ListingStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


article_seq = Sequence(name="listing_article_seq", start=1, increment=1)


class Listing(Base, TimestampMixin):
    __tablename__ = "listings"

    id: Mapped[UUID] = mapped_column(default=uuid4, primary_key=True)
    seller_id: Mapped[UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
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
    telegram_link: Mapped[str | None] = mapped_column(default=None)
    max_link: Mapped[str | None] = mapped_column(default=None)
    deal_terms: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    article_public: Mapped[int] = mapped_column(
        BigInteger,
        article_seq,
        server_default=article_seq.next_value(),
        unique=True,
        index=True,
    )
    total_quota: Mapped[int | None] = mapped_column(
        default=None, nullable=True, comment="None = без ограничений"
    )
    reserved_count: Mapped[int] = mapped_column(default=0, nullable=False)
    completed_count: Mapped[int] = mapped_column(default=0)
