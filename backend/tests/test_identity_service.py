from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from backend.app.modules.auth.dto.user_identity import UserIdentityDTO
from backend.app.modules.auth.exceptions import IdentityAlreadyLinkedError
from backend.app.modules.auth.models.auth_identity import AuthIdentity, AuthProvider
from backend.app.modules.auth.service.identity_service import IdentityService


@pytest.mark.asyncio
async def test_link_identity_does_not_return_identity_owned_by_another_user(session) -> None:
    """Defence against an upsert repository returning the conflict winner."""
    owner_id, caller_id = uuid4(), uuid4()
    service = IdentityService(session)
    service._user_service.lock_user_for_update = AsyncMock()
    service._auth_repo.get_auth_identity_by_user_id = AsyncMock(return_value=None)
    service._auth_repo.create_auth_identity = AsyncMock(
        return_value=AuthIdentity(
            id=uuid4(), user_id=owner_id, auth_provider=AuthProvider.TELEGRAM, provider_user_id="42"
        )
    )

    with pytest.raises(IdentityAlreadyLinkedError):
        await service.link_identity(caller_id, UserIdentityDTO(AuthProvider.TELEGRAM, "42"))
