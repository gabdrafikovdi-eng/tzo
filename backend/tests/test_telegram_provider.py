import json
from datetime import UTC, datetime, timedelta

import pytest
from init_data_py import sign
from init_data_py.errors import InvalidInitDataError

from backend.app.modules.auth.models.auth_identity import AuthProvider
from backend.app.modules.auth.providers.telegram import TelegramProvider


BOT_TOKEN = "123456:TEST_TOKEN"


def make_init_data(user: dict | None, *, auth_date: datetime | None = None) -> str:
    payload = {} if user is None else {"user": json.dumps(user)}
    return sign(payload, BOT_TOKEN, auth_date=auth_date)


def test_authenticate_returns_complete_telegram_identity() -> None:
    init_data = make_init_data({"id": 42, "first_name": "Ada", "last_name": "Lovelace", "username": "ada", "photo_url": "https://example.test/a.png", "language_code": "en"})

    result = TelegramProvider(BOT_TOKEN, 900).authenticate(init_data)

    assert result.provider is AuthProvider.TELEGRAM
    assert result.external_id == "42"
    assert (result.first_name, result.last_name, result.username) == ("Ada", "Lovelace", "ada")
    assert result.avatar_url == "https://example.test/a.png"
    assert result.locale == "en"


@pytest.mark.parametrize(
    "init_data",
    [
        "user=%7B%22id%22%3A42%7D&hash=invalid",
        make_init_data({"id": 42, "first_name": "Ada"}) + "&start_param=changed",
        make_init_data({"id": 42}, auth_date=datetime.now(UTC) - timedelta(hours=1)),
        "not-valid-query-data",
    ],
)
def test_authenticate_rejects_invalid_tampered_expired_and_malformed_data(init_data: str) -> None:
    with pytest.raises(InvalidInitDataError):
        TelegramProvider(BOT_TOKEN, 1).authenticate(init_data)


@pytest.mark.parametrize("user", [None, {}, {"first_name": "No id"}])
def test_authenticate_rejects_missing_or_invalid_telegram_user(user: dict | None) -> None:
    with pytest.raises(InvalidInitDataError):
        TelegramProvider(BOT_TOKEN, 900).authenticate(make_init_data(user))
