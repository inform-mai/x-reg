import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.app import create_app
from app.api.deps import get_current_user
from app.config import Settings, get_settings
from app.db.models import AccessStatus, Base, Department, Employee, User
from app.db.session import get_session

MOCK_USER = User(
    id=uuid.uuid4(),
    full_name="Тестовый пользователь",
    email="tests@example.local",
    password="test_password",
    session_token="test-valid-token-12345",
    is_active=True,
)


@pytest.fixture
def db_engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    with Session(db_engine, expire_on_commit=False) as session:
        yield session
        session.rollback()


@pytest.fixture
def client(db_engine):
    app = create_app()
    settings = Settings(
        _env_file=None,
        database_url="sqlite+pysqlite://",
        dev_user_email="tests@example.local",
        dev_user_full_name="Тестовый пользователь",
    )

    with db_engine.connect() as conn:
        conn.execute(
            User.__table__.insert(),
            {
                "id": MOCK_USER.id,
                "full_name": MOCK_USER.full_name,
                "email": MOCK_USER.email,
                "password": MOCK_USER.password,
                "session_token": MOCK_USER.session_token,
                "is_active": MOCK_USER.is_active,
            }
        )
        conn.commit()

    def override_session():
        with Session(db_engine, expire_on_commit=False) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_current_user] = lambda: MOCK_USER

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def seeded_employees(db_session):
    department = Department(id="it", title="ИТ-отдел")
    db_session.add(department)
    db_session.flush()

    employees = [
        Employee(
            id="i.ivanov",
            full_name="Иванов Иван Иванович",
            position="Разработчик",
            email="ivanov@example.local",
            is_active=True,
            access_status=AccessStatus.actual,
            department_id="it",
        ),
        Employee(
            id="p.petrov",
            full_name="Петров Петр Петрович",
            position="Аналитик",
            email="petrov@example.local",
            is_active=True,
            access_status=AccessStatus.need_grant,
            department_id="it",
        ),
        Employee(
            id="s.sidorova",
            full_name="Сидорова Анна Сергеевна",
            position="HR-менеджер",
            email="sidorova@example.local",
            is_active=False,
            access_status=AccessStatus.need_revoke,
            department_id="it",
        ),
        Employee(
            id="k.kuznetsov",
            full_name="Кузнецов Алексей Владимирович",
            position="Руководитель",
            email="kuznetsov@example.local",
            is_active=False,
            access_status=AccessStatus.revoked,
            department_id="it",
        ),
    ]
    db_session.add_all(employees)
    db_session.commit()
    return employees
