from uuid import uuid4
from types import SimpleNamespace

import pytest

from backend.app.modules.auth.api.dependencies import get_current_user, get_refresh_token
from backend.app.modules.auth.dto.user_session import UserSessionDTO
from backend.app.modules.auth.exceptions import InvalidAccessTokenError, SessionNotFoundError, UnknownRefreshTokenError
from backend.app.modules.user.dto.user import UserDTO


class TokenServiceStub:
    def __init__(self, payload: dict):
        self.payload = payload

    def decode_access_token(self, token: str) -> dict:
        if token == "bad":
            raise InvalidAccessTokenError()
        return self.payload


class SessionServiceStub:
    def __init__(self, value: UserSessionDTO | None):
        self.value = value

    async def get_by_active_session(self, **_: object) -> UserSessionDTO | None:
        return self.value


class UserServiceStub:
    async def get_active_user(self, user_id):
        return UserDTO(id=user_id, name="active", is_active=True)


@pytest.mark.asyncio
async def test_current_user_requires_credentials_and_an_active_matching_session() -> None:
    user_id, session_id = uuid4(), uuid4()
    token = TokenServiceStub({"sub": str(user_id), "sid": str(session_id)})

    with pytest.raises(InvalidAccessTokenError):
        await get_current_user(token, None, UserServiceStub(), SessionServiceStub(None))
    with pytest.raises(SessionNotFoundError):
        await get_current_user(token, SimpleNamespace(credentials="good"), UserServiceStub(), SessionServiceStub(None))

    active = UserSessionDTO(id=session_id, user_id=user_id, refresh_token_hash="h", expires_at=None, revoked_at=None)
    result = await get_current_user(token, SimpleNamespace(credentials="good"), UserServiceStub(), SessionServiceStub(active))
    assert result.id == user_id


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", [{}, {"sub": "bad", "sid": str(uuid4())}, {"sub": str(uuid4()), "sid": "bad"}])
async def test_current_user_rejects_missing_and_non_uuid_claims(payload: dict) -> None:
    with pytest.raises(InvalidAccessTokenError):
        await get_current_user(TokenServiceStub(payload), SimpleNamespace(credentials="good"), UserServiceStub(), SessionServiceStub(None))


def test_refresh_cookie_requires_non_empty_token() -> None:
    assert get_refresh_token("refresh-value") == "refresh-value"
    for value in (None, ""):
        with pytest.raises(UnknownRefreshTokenError):
            get_refresh_token(value)
