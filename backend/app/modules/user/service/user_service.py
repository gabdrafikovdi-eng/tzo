from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.auth.exceptions import UserNotFoundError
from backend.app.modules.user.dto.user import UserDTO
from backend.app.modules.user.repository.user_repo import UserRepository


class UserService:
    def __init__(self, session: AsyncSession):
        self._user_repo = UserRepository(session=session)

    async def create_user(self, name: str) -> UserDTO:
        user = await self._user_repo.create_user(name=name)
        return UserDTO(id=user.id, name=user.name, is_active=user.is_active)

    async def get_active_user(self, user_id: UUID) -> UserDTO:
        user = await self._user_repo.get_user(user_id=user_id, is_active=True)
        if user is None:
            raise UserNotFoundError(message="Активный пользователь не найден")

        return UserDTO(id=user.id, name=user.name, is_active=user.is_active)

    async def lock_user_for_update(self, user_id: UUID) -> UserDTO:
        user = await self._user_repo.lock_user_for_update(user_id=user_id)
        if user is None:
            raise UserNotFoundError(message="Пользователь не найден")
        return UserDTO(id=user.id, name=user.name, is_active=user.is_active)

    async def update_user(self, user_id: UUID, name: str) -> UserDTO:
        user = await self._user_repo.update_user(user_id=user_id, name=name)
        if user:
            return UserDTO(id=user.id, name=user.name, is_active=user.is_active)

        raise UserNotFoundError(message="Ошибка при обновлении пользователя")

    async def delete(self, user_id: UUID) -> None:
        result = await self._user_repo.delete(user_id=user_id)

        if not result:
            raise UserNotFoundError(message="Не удалось удалить пользователя")
