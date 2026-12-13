import logging
import sys
from logging.handlers import RotatingFileHandler
from ..config import get_settings
import os


LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def _set_logger_level(level):
    possible_log_levels = list(LOG_LEVELS.keys())
    if level not in possible_log_levels:
        result = logging.INFO
    else:
        result = LOG_LEVELS.get(level)
    return result


def setup_logging():
    settings = get_settings()
    log_dir = settings.log_dir
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # Формат логов: Дата Время Уровень Имя модуля  Сообщение
    log_format = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
    formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")


    # Хендлер для вывода в файл
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "app.log"),
        maxBytes=20 * 1024 * 1024,
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    # Получаем корневой логгер и очищаем старые хендлеры (чтобы не дублировать логи)
    root_logger = logging.getLogger()

    root_logger.addHandler(file_handler)

    log_level = _set_logger_level(settings.log_level)

    # Устанавливаем уровень логирования
    root_logger.setLevel(log_level)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)
