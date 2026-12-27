from typing import Any

from fastapi import status

from backend.app.core.exceptions import AppException


class ListingError(AppException):
    def __init__(
        self,
        message: str,
        commit_on_error: bool = False,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "LISTING_ERROR",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, commit_on_error, status_code, error_code, details)


class EmptyUpdateDataError(ListingError):
    def __init__(self, message="Ошибка: пустые данные для обновления"):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="LISTING_EMPTY_UPDATE_DATA_ERROR",
        )


class ListingNotFoundError(ListingError):
    def __init__(self, message="Объявление не найдено"):
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="LISTING_NOT_FOUND",
        )


class ListingAccessDeniedError(ListingError):
    def __init__(self, message="Нет доступа к объявлению"):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="LISTING_ACCESS_DENIED",
        )
