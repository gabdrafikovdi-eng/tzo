from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.base import Base, TimestampMixin


class SellerStatus(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"
    INACTIVE = "inactive"


class Seller(Base, TimestampMixin):
    __tablename__ = "sellers"

    id: Mapped[UUID] = mapped_column(default=uuid4, primary_key=True)
    owner_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
    )
    status: Mapped[SellerStatus] = mapped_column(
        Enum(
            SellerStatus,
            name="seller_status",
            native_enum=False,
            values_callable=lambda enum: [x.value for x in enum],
        ),
        default=SellerStatus.ACTIVE,
    )
    brand_name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(
        String(1000), default=None, nullable=True
    )
    telegram_link: Mapped[str | None] = mapped_column(default=None)
    max_link: Mapped[str | None] = mapped_column(default=None)
