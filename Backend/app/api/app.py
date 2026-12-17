import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.routes import router, pages_router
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

    BASE_DIR = Path(__file__).resolve().parents[3]
    FRONTEND_DIR = BASE_DIR / "Frontend"

    app.include_router(router)
    app.include_router(pages_router)

    if FRONTEND_DIR.exists():
        app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
        app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")
        app.mount("/partials", StaticFiles(directory=str(FRONTEND_DIR / "partials")), name="partials")
    else:
        logger.warning(f"Directory Frontend not found on path: {FRONTEND_DIR}")

    return app
