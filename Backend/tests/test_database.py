import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    AccessStatus,
    Base,
    Blacklist,
    Department,
    Employee,
    Report,
    ReportAction,
    ReportItem,
    ReportMode,
    User,
)


def test_database_metadata_contains_all_project_tables():
    assert set(Base.metadata.tables) == {
        "departments",
        "employees",
        "users",
        "reports",
        "report_items",
        "blacklist",
    }


def test_employee_requires_existing_department(db_session):
    db_session.add(
        Employee(
            id="employee.without.department",
            full_name="Тестовый Сотрудник",
            is_active=True,
            access_status=AccessStatus.need_grant,
            department_id="missing",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_user_email_must_be_unique(db_session):
    db_session.add_all([
        User(full_name="Первый", email="same@example.local"),
        User(full_name="Второй", email="same@example.local"),
    ])

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_employee_identifier_must_be_unique(db_session):
    db_session.add(Department(id="it", title="ИТ"))
    db_session.flush()
    db_session.add_all([
        Employee(id="same.login", full_name="Первый", department_id="it"),
        Employee(id="same.login", full_name="Второй", department_id="it"),
    ])

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_blacklist_allows_only_one_record_per_employee(db_session):
    department = Department(id="it", title="ИТ")
    user = User(full_name="Администратор", email="admin@example.local", password="1234567")
    db_session.add_all([department, user])
    db_session.flush()
    employee = Employee(
        id="i.ivanov",
        full_name="Иванов Иван Иванович",
        department_id="it",
    )
    db_session.add(employee)
    db_session.flush()
    db_session.add_all([
        Blacklist(employee_id=employee.id, created_by=user.id),
        Blacklist(employee_id=employee.id, created_by=user.id),
    ])

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_deleting_report_also_deletes_its_items(db_session):
    user = User(full_name="Администратор", email="admin@example.local", password="1234567")
    db_session.add(user)
    db_session.flush()
    report = Report(
        mode=ReportMode.full,
        file_name="report.pdf",
        employee_count=1,
        created_by=user.id,
    )
    db_session.add(report)
    db_session.flush()
    item = ReportItem(
        report_id=report.id,
        employee_id="deleted.employee",
        action=ReportAction.actual,
        full_name="Сотрудник из снимка",
    )
    db_session.add(item)
    db_session.commit()

    db_session.delete(report)
    db_session.commit()

    assert db_session.query(Report).count() == 0
    assert db_session.query(ReportItem).count() == 0


def test_report_item_employee_id_is_snapshot_not_foreign_key():
    employee_id_column = Base.metadata.tables["report_items"].c.employee_id

    assert len(employee_id_column.foreign_keys) == 0
