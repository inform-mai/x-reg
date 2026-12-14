from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.services.errors import (
    OrgStructureClientError,
    PdfRenderError,
    ServiceError,
)


def create_app() -> FastAPI:
    app = FastAPI(title="X-reg", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5500",
            "http://localhost:5500",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "http://127.0.0.1:8080",
            "http://localhost:8080",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(ServiceError)
    async def service_error_handler(request: Request, exc: ServiceError):
        return JSONResponse(
            status_code=exc.code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(OrgStructureClientError)
    @app.exception_handler(PdfRenderError)
    async def service_unavailable_handler(request: Request, exc: RuntimeError):
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc)},
        )

    app.include_router(router)
    return app
