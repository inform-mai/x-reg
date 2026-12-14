import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.routes import router
from app.services.errors import ServiceError

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(title="X-reg", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ServiceError)
    async def service_error_handler(request: Request, exc: ServiceError):
        return JSONResponse(
            status_code=exc.code,
            content={"detail": exc.detail},
        )

    app.include_router(router)

    BASE_DIR = Path(__file__).resolve().parents[3]
    FRONTEND_DIR = BASE_DIR / "Frontend"

    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
    else:
        logger.warning(f"Directory Frontend not found on path: {FRONTEND_DIR}")

    return app
