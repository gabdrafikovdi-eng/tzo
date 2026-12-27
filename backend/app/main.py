from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.app.core.exceptions import AppException
from backend.app.modules.auth.api.auth_router import auth_router
from backend.app.modules.listings.api.router import listing_router
from backend.app.modules.sellers.api.router import seller_router
from backend.app.modules.user.api.user_router import user_router


def create_app() -> FastAPI:
    """Create the HTTP application and register its public modules."""
    app = FastAPI()

    @app.exception_handler(AppException)
    async def app_exception_handler(
        request: Request, exc: AppException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    app.include_router(auth_router)
    app.include_router(user_router)
    app.include_router(seller_router)
    app.include_router(listing_router)
    return app


app = create_app()
