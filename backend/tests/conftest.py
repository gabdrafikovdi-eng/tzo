import asyncio
import os
import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.app.core.config import data_base_conf
from backend.app.core.exceptions import AppException
from backend.app.core.session import get_async_session
from backend.app.main import create_app
from backend.app.modules.auth.dto.user_session import UserSessionDTO
from backend.app.modules.auth.dto.token_pair import TokenPairDTO
from backend.app.modules.auth.repository.auth_identity import AuthIdentityRepo
from backend.app.modules.auth.repository.refresh_token import RefreshTokenRepo
from backend.app.modules.auth.repository.user_session import UserSessionRepo
from backend.app.modules.auth.service.auth_service import AuthService
from backend.app.modules.auth.service.identity_service import IdentityService
from backend.app.modules.auth.service.session_service import SessionService
from backend.app.modules.auth.service.token_service import TokenService
from backend.app.modules.user.models.user import User
from backend.app.modules.user.repository.user_repo import UserRepository
from backend.app.modules.user.service.user_service import UserService

from pathlib import Path

test_database_url = os.getenv("TEST_DATABASE_URL")
if test_database_url is None:
    _env_file = Path(__file__).resolve().parent.parent / ".env"
    if _env_file.exists():
        for _line in _env_file.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _key, _, _value = _line.partition("=")
                if _key.strip() == "TEST_DATABASE_URL":
                    test_database_url = _value.strip()
                    break

if test_database_url is None:
    test_database_url = data_base_conf.DATABASE_URL.rsplit("/", 1)[0] + "/" + (
        data_base_conf.POSTGRES_DB + "-test"
    )

# A typo in TEST_DATABASE_URL must never turn the test suite into a destructive
# operation against the developer's database.  Do this check at collection
# time, before an engine or a connection is created.  The URLs themselves are
# deliberately not included in the error message because they may contain a
# password.
if test_database_url == data_base_conf.DATABASE_URL:
    raise RuntimeError(
        "TEST_DATABASE_URL must point to a dedicated test database, not the "
        "configured application database"
    )

test_engine = create_async_engine(test_database_url, poolclass=NullPool)
test_session_factory = async_sessionmaker(
    bind=test_engine, autoflush=False, expire_on_commit=False
)


@pytest.fixture
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.run_until_complete(test_engine.dispose())
    loop.close()


@pytest_asyncio.fixture
async def session() -> AsyncGenerator[AsyncSession, None]:
    """Создаёт сессию БД с транзакцией, которая откатывается после теста."""
    async with test_session_factory() as sess:
        try:
            yield sess
        finally:
            await sess.rollback()


@pytest_asyncio.fixture
async def user_session_repo(session: AsyncSession) -> UserSessionRepo:
    return UserSessionRepo(session=session)


@pytest_asyncio.fixture
async def refresh_token_repo(session: AsyncSession) -> RefreshTokenRepo:
    return RefreshTokenRepo(session=session)


@pytest_asyncio.fixture
async def auth_identity_repo(session: AsyncSession) -> AuthIdentityRepo:
    return AuthIdentityRepo(session=session)


@pytest_asyncio.fixture
async def user_repo(session: AsyncSession) -> UserRepository:
    return UserRepository(session=session)


@pytest_asyncio.fixture
async def token_service() -> TokenService:
    return TokenService()


@pytest_asyncio.fixture
async def session_service(session: AsyncSession) -> SessionService:
    return SessionService(session=session)


@pytest_asyncio.fixture
async def user_service(session: AsyncSession) -> UserService:
    return UserService(session=session)


@pytest_asyncio.fixture
async def identity_service(session: AsyncSession) -> IdentityService:
    return IdentityService(session=session)


@pytest_asyncio.fixture
async def auth_service(session: AsyncSession) -> AuthService:
    return AuthService(session=session)


@pytest_asyncio.fixture
async def test_user_id(user_repo: UserRepository) -> UUID:
    user = await user_repo.create_user(name="Test user")
    return user.id


@pytest_asyncio.fixture
async def test_session_id() -> UUID:
    return uuid4()


@pytest_asyncio.fixture
async def sample_refresh_token_hash() -> str:
    import hashlib
    return hashlib.sha256(b"test-refresh-token").hexdigest()


@pytest_asyncio.fixture
async def created_session(
    session_service: SessionService,
    sample_refresh_token_hash: str,
    test_user_id: UUID,
) -> UserSessionDTO:
    return await session_service.create_session(
        user_id=test_user_id,
        refresh_token_hash=sample_refresh_token_hash,
    )


async def _delete_user_graph(
    factory: async_sessionmaker[AsyncSession], user_id: UUID
) -> None:
    async with factory() as cleanup_session:
        await cleanup_session.execute(delete(User).where(User.id == user_id))
        await cleanup_session.commit()


def _test_session_dependency(
    factory: async_sessionmaker[AsyncSession],
):
    async def get_test_session() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as db_session:
            await db_session.begin()
            try:
                yield db_session
            except AppException as exc:
                if exc.commit_on_error:
                    await db_session.commit()
                else:
                    await db_session.rollback()
                raise
            except BaseException:
                await db_session.rollback()
                raise
            else:
                await db_session.commit()

    return get_test_session


@pytest_asyncio.fixture
async def client_factory(session: AsyncSession):
    """Фабрика httpx-клиентов с переопределённой зависимостью get_async_session."""
    factory = async_sessionmaker(bind=session.bind, expire_on_commit=False)
    created: list[tuple[httpx.AsyncClient, object]] = []

    async def make_client() -> httpx.AsyncClient:
        app = create_app()
        app.dependency_overrides[get_async_session] = _test_session_dependency(factory)
        transport = httpx.ASGITransport(app=app)
        client = httpx.AsyncClient(transport=transport, base_url="https://test")
        await client.__aenter__()
        created.append((client, app))
        return client

    try:
        yield make_client
    finally:
        for client, app in created:
            await client.aclose()
            app.dependency_overrides.clear()


async def _seed_user_session(seed_factory: async_sessionmaker[AsyncSession]) -> tuple[UUID, UUID, str]:
    token_service = TokenService()
    refresh_hash = token_service.hash_refresh_token(secrets.token_urlsafe(32))
    async with seed_factory() as seed_session:
        user = await UserRepository(seed_session).create_user(name="seed user")
        user_id = user.id
        created = await SessionService(seed_session).create_session(
            user_id=user_id,
            refresh_token_hash=refresh_hash,
        )
        session_id = created.id
        await seed_session.commit()
    access_token = token_service.create_access_token(user_id, session_id)
    return user_id, session_id, access_token


@pytest_asyncio.fixture
async def auth_client(client_factory, session: AsyncSession):
    """Аутентифицированный клиент: пользователь + активная сессия + Bearer-токен."""
    seed_factory = async_sessionmaker(bind=session.bind, expire_on_commit=False)
    user_id, _session_id, access_token = await _seed_user_session(seed_factory)

    client = await client_factory()
    client.headers["Authorization"] = f"Bearer {access_token}"

    try:
        yield client, user_id
    finally:
        await client.aclose()
        async with seed_factory() as cleanup_session:
            await cleanup_session.execute(delete(User).where(User.id == user_id))
            await cleanup_session.commit()


@pytest_asyncio.fixture
async def other_user(client_factory, session: AsyncSession):
    """Второй аутентифицированный пользователь без кабинета."""
    seed_factory = async_sessionmaker(bind=session.bind, expire_on_commit=False)
    user_id, _session_id, access_token = await _seed_user_session(seed_factory)

    client = await client_factory()
    client.headers["Authorization"] = f"Bearer {access_token}"

    try:
        yield client, user_id
    finally:
        await client.aclose()
        async with seed_factory() as cleanup_session:
            await cleanup_session.execute(delete(User).where(User.id == user_id))
            await cleanup_session.commit()


@pytest_asyncio.fixture
async def seller_user(auth_client):
    """Пользователь с созданным кабинетом через POST /sellers."""
    client, user_id = auth_client
    response = await client.post(
        "/sellers",
        json={"brand_name": "Test Brand", "description": "A test brand description"},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    seller_id = data["id"]
    assert data["owner_user_id"] == str(user_id)
    return client, user_id, seller_id


@pytest_asyncio.fixture
async def listing(seller_user):
    """Объявление, созданное продавцом через POST /listings."""
    client, _user_id, seller_id = seller_user
    payload = {
        "title": "Test listing",
        "description": "A valid listing description with enough length",
        "price": "100.00",
        "discount_price": "90.00",
        "discount_percent": "10.00",
        "status": "active",
    }
    response = await client.post("/listings", json=payload)
    assert response.status_code == 201, response.text
    data = response.json()
    listing_id = data["id"]
    assert data["seller_id"] == str(seller_id)
    assert isinstance(data["article_public"], int)
    return listing_id
