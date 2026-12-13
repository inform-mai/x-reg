import logging
import uvicorn

from app.config import get_settings
from app.db.session import init_db
from app.api.app import create_app
from app.core.logger import setup_logging

__all__ = ["app", "create_app"]

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Starting X-reg application initialization...")
    settings = get_settings()
    logger.info(f"Loaded configuration: HOST={settings.api_host}, PORT={settings.api_port}")
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    setup_logging()
    logger.info(f"Starting Uvicorn server on {settings.api_host}:{settings.api_port}")

    config = uvicorn.Config(
        "app.api.app:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
    )
    uvicorn.Server(config).run()
