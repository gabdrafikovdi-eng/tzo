from fastapi import status

from backend.app.core.exceptions import AppException


class SellerError(AppException):
    def __init__(self, message: str = "Listing Error"):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="LISTING_ERROR",
        )


class EmptyUpdateDataError(SellerError):
    def __init__(self, message="Ошибка: пустые данные для обновления"):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="LISTING_EMPTY_UPDATE_DATA_ERROR",
        )


class ListingNotFoundError(SellerError):
    def __init__(self, message="Объявление не найдено"):
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="LISTING_NOT_FOUND",
        )
