# Развертывание и тестирование

## Переменные окружения
Все настройки управляются через `pydantic-settings`. Основной файл: `.env` (см. `Backend/.env.example`).

| Переменная | Описание | Пример |
|------------|----------|--------|
| `DATABASE_URL` | Строка подключения к PostgreSQL | `postgresql+psycopg://user:pass@localhost:5432/x_reg_db` |
| `DEV_USER_EMAIL` | Email dev-пользователя | `admin@x-reg.local` |
| `DEV_USER_FULL_NAME` | Имя dev-пользователя | `Администратор` |
| `API_HOST` | Хост для Uvicorn | `0.0.0.0` |
| `API_PORT` | Порт для Uvicorn | `8159` |
| `LOG_LEVEL` | Уровень логирования | `INFO` или `DEBUG` |

## Работа с базой данных
1. Убедитесь, что PostgreSQL запущен (можно проверить через pgAdmin).
2. Создайте базу данных: `CREATE DATABASE x_reg_db;`
3. При первом запуске `python main.py` SQLAlchemy автоматически создаст все таблицы (`Base.metadata.create_all`).

## Запуск тестов
Проект покрыт unit-, API-тестами и тестами Базы данных с использованием `pytest`. Для тестов используется легковесная SQLite in-memory база данных (настраивается в `tests/conftest.py` с включенным `PRAGMA foreign_keys=ON`).

```bash
cd Backend
pip install -r tests/requirements-test.txt
pytest
```

## Структура тестов:
- **test_unit.py**: Проверка изолированных функций и сервисов.
- **test_database.py**: Проверка корректности работы репозиториев и ORM-моделей.
- **test_api.py**: Интеграционное тестирование эндпоинтов через TestClient.