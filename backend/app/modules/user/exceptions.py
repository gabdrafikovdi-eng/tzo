from typing import Any

from fastapi import status

from backend.app.core.exceptions import AppException


class UserError(AppException):
    def __init__(
        self,
        message: str,
        commit_on_error: bool = False,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "USER_ERROR",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, commit_on_error, status_code, error_code, details)
