from typing import Any

from fastapi import status


class AppException(Exception):
    """Базовое исключение приложения. Мост между доменной ошибкой и HTTP-ответом"""

    def __init__(
        self,
        message: str,
        commit_on_error: bool = False,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details
        self.commit_on_error = commit_on_error
        super().__init__(message)

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"
