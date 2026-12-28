import asyncio
from decimal import Decimal
from uuid import uuid4

from backend.app.core.session import async_session_factory
from backend.app.modules.auth.models.auth_identity import AuthIdentity, AuthProvider
from backend.app.modules.listings.models.listings import Listing, ListingStatus
from backend.app.modules.sellers.models.seller import Seller, SellerStatus
from backend.app.modules.user.models.user import User
from sqlalchemy import delete


async def main() -> None:
    users = [
        User(id=uuid4(), name="Ivan Ivanov", is_active=True),
        User(id=uuid4(), name="Maria Petrova", is_active=True),
    ]
    sellers = [
        Seller(
            id=uuid4(),
            owner_user_id=users[0].id,
            status=SellerStatus.ACTIVE,
            brand_name="TechShop",
            description="Электроника и гаджеты",
        ),
        Seller(
            id=uuid4(),
            owner_user_id=users[1].id,
            status=SellerStatus.ACTIVE,
            brand_name="ModaStyle",
            description="Одежда и обувь",
        ),
    ]
    auth_identities = [
        AuthIdentity(
            id=uuid4(),
            user_id=users[0].id,
            auth_provider=AuthProvider.TELEGRAM,
            provider_user_id="tg_ivan_001",
        ),
        AuthIdentity(
            id=uuid4(),
            user_id=users[1].id,
            auth_provider=AuthProvider.TELEGRAM,
            provider_user_id="tg_maria_002",
        ),
    ]
    listings = [
        Listing(
            seller_id=sellers[0].id,
            title="iPhone 15 128GB",
            description="Новый iPhone 15 в идеальном состоянии, без царапин.",
            price=Decimal("89999.00"),
            discount_price=Decimal("84999.00"),
            discount_percent=Decimal("94.45"),
            status=ListingStatus.ACTIVE,
            telegram_link="https://t.me/techshop",
            deal_terms=["Самовывоз", "Курьер по Москве"],
            total_quota=5,
        ),
        Listing(
            seller_id=sellers[0].id,
            title="Samsung Galaxy S24",
            description="Флагманский смартфон с экраном Dynamic AMOLED 2X.",
            price=Decimal("74999.00"),
            discount_price=Decimal("69999.00"),
            discount_percent=Decimal("93.33"),
            status=ListingStatus.ACTIVE,
            deal_terms=["Курьер", "Почта России"],
            total_quota=3,
        ),
        Listing(
            seller_id=sellers[0].id,
            title="MacBook Air M2",
            description="Ноутбук Apple, состояние б/у, аккумулятор 95%.",
            price=Decimal("99999.00"),
            discount_price=Decimal("89999.00"),
            status=ListingStatus.DRAFT,
            deal_terms=["Самовывоз"],
            total_quota=1,
        ),
        Listing(
            seller_id=sellers[1].id,
            title="Кроссовки Nike Air Max",
            description="Мужские кроссовки, размер 42,	new.",
            price=Decimal("12999.00"),
            discount_price=Decimal("10999.00"),
            discount_percent=Decimal("84.62"),
            status=ListingStatus.ACTIVE,
            deal_terms=["Самовывоз", "Почта России"],
            total_quota=10,
        ),
        Listing(
            seller_id=sellers[1].id,
            title="Джинсы Levi's 501",
            description="Классические джинсы, размер W32 L32.",
            price=Decimal("8499.00"),
            discount_price=Decimal("7499.00"),
            status=ListingStatus.ACTIVE,
            deal_terms=["Курьер"],
            total_quota=7,
        ),
        Listing(
            seller_id=sellers[1].id,
            title="Зимняя куртка",
            description="Пуховик женский, размер M, цвет черный.",
            price=Decimal("15999.00"),
            discount_price=Decimal("12999.00"),
            status=ListingStatus.ARCHIVED,
            deal_terms=["Самовывоз"],
            total_quota=None,
        ),
    ]

    async with async_session_factory() as session:
        await session.execute(delete(Listing))
        await session.execute(delete(Seller))
        await session.execute(delete(AuthIdentity))
        await session.execute(delete(User))
        session.add_all(users)
        await session.flush()
        session.add_all(sellers)
        await session.flush()
        session.add_all(auth_identities)
        await session.flush()
        session.add_all(listings)
        await session.flush()
        await session.commit()

        print(f"Created {len(users)} users, {len(sellers)} sellers, {len(listings)} listings")
        for s in sellers:
            print(f"  seller {s.brand_name}: id={s.id}")
        for l in listings:
            print(f"  listing {l.title}: id={l.id}, status={l.status}, article={l.article_public}")


if __name__ == "__main__":
    asyncio.run(main())
