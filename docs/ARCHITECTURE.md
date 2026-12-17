# Архитектура проекта X-Registry

## Высокоуровневая архитектура
Проект построен по классической клиент-серверной архитектуре:
1. **Клиент (Frontend)**: Статические HTML/JS/CSS файлы, которые отдаются FastAPI через `HTMLResponse`. Взаимодействие с сервером происходит через `fetch`-запросы к `/api/v1/...`.
2. **Сервер (Backend)**: FastAPI-приложение, реализующее RESTful API. Использует dependency injection для управления сессиями БД и аутентификацией.
3. **База данных**: PostgreSQL. Взаимодействие через SQLAlchemy 2.0 (ORM, декларативные модели с аннотацией типов `Mapped`).

## Структура репозитория
```text
x-reg/
├── Backend/
│   ├── app/
│   │   ├── api/          # Роутеры, схемы Pydantic, мапперы, зависимости (deps.py)
│   │   ├── core/         # Конфигурация логирования (logger.py)
│   │   ├── db/           # Модели SQLAlchemy (models.py), репозитории (repo.py), сессии
│   │   └── services/     # Бизнес-логика (reports.py, org_structure.py, pdf.py)
│   ├── tests/            # Unit и API тесты (pytest)
│   ├── main.py           # Точка входа, инициализация БД и запуск Uvicorn
│   └── requirements.txt  # Зависимости Python
├── Frontend/
│   ├── css/              # Стили (common.css, access.css)
│   ├── js/               # Клиентская логика (api.js, access.js, login.js и др.)
│   ├── partials/         # Переиспользуемые HTML-фрагменты (header, modals)
│   └── *.html            # Основные страницы (login, access, profile, history)
└── docs/                 # Документация проекта
```

## Схема базы данных
Основные сущности (см. Backend/app/db/models.py):
- **Department** (*Подразделения*)
  - id (PK), title
- **Employee** (*Сотрудники*)
  - id (PK), full_name, position, phone, email, is_active, access_status (Enum: actual, need_grant, need_revoke, revoked, blacklisted), department_id (FK).
- **User** (*Пользователи системы* / *HR*)
  - id (UUID, PK), full_name, email (unique), password, session_token, is_active, employee_id (FK, опционально).
  - Constraint: длина пароля > 6 символов (CheckConstraint).
- **Report** (*Отчеты*)
  - id (UUID, PK), created_at, mode (Enum: full, changes_only), comment, file_name, employee_count, created_by (FK -> User).
- **ReportItem** (*Записи в отчете*)
  - id (UUID, PK), report_id (FK), employee_id, action (Enum: actual, grant, revoke), full_name, position, department_title и др.
- **Blacklist** (*Черный список*)
  - id (UUID, PK), employee_id (FK, unique), reason, created_at, created_by (FK -> User).

## Ключевые сервисы 
- **ReportService**: Отвечает за сбор данных для отчета в зависимости от режима и генерацию PDF через PdfReportRenderer (ReportLab, с поддержкой кириллицы через шрифт DejaVuSans).
- **OrgStructureSyncService**: Обрабатывает JSON-снэпшоты организационной структуры, обновляя или создавая записи Department и Employee.
- **EmployeeRepo** / **UserRepo**: Инкапсулируют логику работы с БД (CRUD, поиск, фильтрация по статусам), следуя паттерну Репозиторий.