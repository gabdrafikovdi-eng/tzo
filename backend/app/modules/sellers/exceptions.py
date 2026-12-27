from typing import Any

from fastapi import status

from backend.app.core.exceptions import AppException


class SellerError(AppException):
    def __init__(
        self,
        message: str,
        commit_on_error: bool = False,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "SELLER_ERROR",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, commit_on_error, status_code, error_code, details)


class SellerCreatedError(SellerError):
    def __init__(self, message="Ошибка при создании Seller"):
        super().__init__(
            message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="SELLER_CREATE_ERROR",
        )


class SellerNotFoundError(SellerError):
    def __init__(self, message="Seller не найден"):
        super().__init__(
            message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="SELLER_NOT_FOUND",
        )


class SellerUpdatedError(SellerError):
    def __init__(self, message="Ошибка при обновлении Seller"):
        super().__init__(
            message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="SELLER_UPDATED_ERROR",
        )


class SellerAlreadyExistsError(SellerError):
    def __init__(self, message="У пользователя уже есть Seller"):
        super().__init__(
            message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="SELLER_ALREADY_EXISTS_ERROR",
        )
