from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.auth.dto.auth_identity import AuthIdentityDTO
from backend.app.modules.auth.dto.resolved_identity import ResolvedIdentityDTO
from backend.app.modules.auth.dto.user_identity import UserIdentityDTO
from backend.app.modules.auth.exceptions import (
    IdentityAlreadyLinkedError,
    IdentityDeleteError,
    IdentityResolutionError,
    LastIdentityError,
)
from backend.app.modules.auth.models.auth_identity import AuthProvider
from backend.app.modules.auth.repository.auth_identity import AuthIdentityRepo
from backend.app.modules.user.dto.user import UserDTO
from backend.app.modules.user.service.user_service import UserService


class IdentityService:
    def __init__(self, session: AsyncSession):
        self._session = session
        self._auth_repo = AuthIdentityRepo(session=session)
        self._user_service = UserService(session=session)

    async def resolve(
        self,
        identity: UserIdentityDTO,
    ) -> ResolvedIdentityDTO:
        """
        Находит внешнюю идентичность.

        Если она существует:
            возвращает пользователя и идентичность.

        Если отсутствует:
            создаёт пользователя,
            создаёт внешнюю идентичность,
            возвращает оба объекта.
        """
        existing = await self._auth_repo.get_auth_identity_by_user_id(
            auth_provider=identity.provider, provider_user_id=identity.external_id
        )
        if existing is not None and existing.user is not None:
            return ResolvedIdentityDTO(
                user=UserDTO(
                    id=existing.user.id,
                    name=existing.user.name,
                    is_active=existing.user.is_active,
                ),
                identity=AuthIdentityDTO(
                    id=existing.id,
                    user_id=existing.user_id,
                    auth_provider=existing.auth_provider,
                    provider_user_id=existing.provider_user_id,
                ),
            )

        async with self._session.begin_nested() as sp:
            new_user = await self._user_service.create_user(name=identity.first_name)
            new_identity = await self._auth_repo.create_auth_identity(
                user_id=new_user.id,
                auth_provider=identity.provider,
                provider_user_id=identity.external_id,
            )
            if new_identity is None:
                await sp.rollback()

        if new_user is not None and new_identity is not None:
            return ResolvedIdentityDTO(
                user=UserDTO(
                    id=new_user.id,
                    name=new_user.name,
                    is_active=new_user.is_active,
                ),
                identity=AuthIdentityDTO(
                    id=new_identity.id,
                    user_id=new_identity.user_id,
                    auth_provider=new_identity.auth_provider,
                    provider_user_id=new_identity.provider_user_id,
                ),
            )

        winner = await self._auth_repo.get_auth_identity_by_user_id(
            auth_provider=identity.provider, provider_user_id=identity.external_id
        )
        if winner is None or winner.user is None:
            raise IdentityResolutionError(
                message="Не удалось получить данные пользователя после конфликта при входе"
            )

        return ResolvedIdentityDTO(
            user=UserDTO(
                id=winner.user.id,
                name=winner.user.name,
                is_active=winner.user.is_active,
            ),
            identity=AuthIdentityDTO(
                id=winner.id,
                user_id=winner.user_id,
                auth_provider=winner.auth_provider,
                provider_user_id=winner.provider_user_id,
            ),
        )

    async def link_identity(
        self,
        user_id: UUID,
        identity: UserIdentityDTO,
    ) -> AuthIdentityDTO:
        """
        Привязывает новую внешнюю идентичность
        к существующему пользователю.
        """
        await self._user_service.lock_user_for_update(user_id=user_id)

        auth_identity = await self._auth_repo.get_auth_identity_by_user_id(
            auth_provider=identity.provider,
            provider_user_id=identity.external_id,
        )
        if auth_identity is not None:
            if auth_identity.user_id != user_id:
                raise IdentityAlreadyLinkedError()
            return AuthIdentityDTO(
                id=auth_identity.id,
                user_id=auth_identity.user_id,
                auth_provider=auth_identity.auth_provider,
                provider_user_id=auth_identity.provider_user_id,
            )

        new_auth_identity = await self._auth_repo.create_auth_identity(
            user_id=user_id,
            auth_provider=identity.provider,
            provider_user_id=identity.external_id,
        )
        if new_auth_identity is not None:
            # The repository may return the winning row for an upsert-style
            # implementation.  Never expose an identity owned by another
            # user in that case.
            if new_auth_identity.user_id != user_id:
                raise IdentityAlreadyLinkedError()
            return AuthIdentityDTO(
                id=new_auth_identity.id,
                user_id=new_auth_identity.user_id,
                auth_provider=new_auth_identity.auth_provider,
                provider_user_id=new_auth_identity.provider_user_id,
            )

        winner = await self._auth_repo.get_auth_identity_by_user_id(
            auth_provider=identity.provider, provider_user_id=identity.external_id
        )

        if winner is None:
            raise IdentityResolutionError(
                message="Идентичность не найдена после конфликта"
            )
        if winner.user_id != user_id:
            raise IdentityAlreadyLinkedError()

        return AuthIdentityDTO(
            id=winner.id,
            user_id=winner.user_id,
            auth_provider=winner.auth_provider,
            provider_user_id=winner.provider_user_id,
        )

    async def unlink_identity(
        self, user_id: UUID, provider: AuthProvider, provider_user_id: str
    ) -> None:
        """
        Отвязывает внешнюю идентичность.
        Не позволяет удалить последний способ входа.
        """
        await self._user_service.lock_user_for_update(user_id=user_id)

        count_auth = await self._auth_repo.count_auth_identities(user_id=user_id)
        if count_auth <= 1:
            raise LastIdentityError()

        if not await self._auth_repo.delete_auth_identity(
            user_id=user_id,
            auth_provider=provider,
            provider_user_id=provider_user_id,
        ):
            raise IdentityDeleteError(message="Не удалось удалить идентичность")
