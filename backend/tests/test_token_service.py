from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings
from backend.app.modules.auth.exceptions import InvalidAccessTokenError
from backend.app.modules.auth.service.token_service import TokenService


def test_access_token_contains_and_decodes_required_claims() -> None:
    service = TokenService()
    user_id, session_id = uuid4(), uuid4()

    payload = service.decode_access_token(service.create_access_token(user_id, session_id))

    assert payload["sub"] == str(user_id)
    assert payload["sid"] == str(session_id)
    assert payload["type"] == "access"
    assert isinstance(payload["iat"], int)
    assert isinstance(payload["exp"], int)


@pytest.mark.parametrize(
    "payload",
    [
        {"sub": str(uuid4()), "sid": str(uuid4()), "type": "refresh"},
        {"sub": "not-a-uuid", "sid": str(uuid4()), "type": "access"},
        {"sub": str(uuid4()), "sid": "not-a-uuid", "type": "access"},
        {"sub": str(uuid4()), "sid": str(uuid4())},
    ],
)
def test_invalid_claims_are_normalized_to_domain_error(payload: dict) -> None:
    service = TokenService()
    payload.setdefault("iat", datetime.now(UTC))
    payload.setdefault("exp", datetime.now(UTC) + timedelta(minutes=1))
    token = jwt.encode(payload, service._settings.JWT_SECRET_KEY, algorithm="HS256")

    with pytest.raises(InvalidAccessTokenError):
        service.decode_access_token(token)


def test_expired_wrong_secret_and_malformed_tokens_are_rejected() -> None:
    service = TokenService()
    payload = {
        "sub": str(uuid4()), "sid": str(uuid4()), "type": "access",
        "iat": datetime.now(UTC) - timedelta(minutes=2),
        "exp": datetime.now(UTC) - timedelta(minutes=1),
    }
    expired = jwt.encode(payload, service._settings.JWT_SECRET_KEY, algorithm="HS256")
    foreign = jwt.encode({**payload, "exp": datetime.now(UTC) + timedelta(minutes=1)}, "x" * 32, algorithm="HS256")

    for token in (expired, foreign, "not.a.jwt"):
        with pytest.raises(InvalidAccessTokenError):
            service.decode_access_token(token)


def test_refresh_tokens_are_random_and_only_sha256_hashes_are_persistable() -> None:
    service = TokenService()
    first, second = service.create_refresh_token(), service.create_refresh_token()

    assert first != second
    assert service.hash_refresh_token(first) == service.hash_refresh_token(first)
    assert service.hash_refresh_token(first) != service.hash_refresh_token(second)
    assert len(service.hash_refresh_token(first)) == 64
    assert all(char in "0123456789abcdef" for char in service.hash_refresh_token(first))


def test_security_settings_reject_weak_secret_and_non_httponly_cookie() -> None:
    base = {"TELEGRAM_BOT": "token", "JWT_SECRET_KEY": "x" * 32}
    assert Settings(**base).ACCESS_TOKEN_EXPIRE_MINUTES == 15
    with pytest.raises(ValidationError):
        Settings(**{**base, "JWT_SECRET_KEY": "short"})
    with pytest.raises(ValidationError):
        Settings(**{**base, "HTTPONLY": False})
