import pytest

from app.api.mappers import ACCESS_STATUS_TITLES, employee_to_schema
from app.api.schemas import OrgEmployeeSnapshot
from app.db.models import AccessStatus, Department, Employee
from app.services.org_structure import OrgStructureSyncService


@pytest.mark.parametrize(
    ("current", "is_active", "expected"),
    [
        (AccessStatus.actual, True, AccessStatus.actual),
        (AccessStatus.need_grant, True, AccessStatus.need_grant),
        (AccessStatus.need_revoke, True, AccessStatus.actual),
        (AccessStatus.revoked, True, AccessStatus.need_grant),
        (AccessStatus.blacklisted, True, AccessStatus.blacklisted),
        (AccessStatus.actual, False, AccessStatus.need_revoke),
        (AccessStatus.need_grant, False, AccessStatus.revoked),
        (AccessStatus.need_revoke, False, AccessStatus.need_revoke),
        (AccessStatus.revoked, False, AccessStatus.revoked),
        (AccessStatus.blacklisted, False, AccessStatus.blacklisted),
    ],
)
def test_next_access_status(current, is_active, expected):
    assert OrgStructureSyncService._next_status(current, is_active) == expected


def test_employee_mapper_returns_readable_status():
    department = Department(id="it", title="ИТ-отдел")
    employee = Employee(
        id="i.ivanov",
        full_name="Иванов Иван Иванович",
        is_active=True,
        access_status=AccessStatus.need_grant,
        department_id="it",
    )
    employee.department = department

    result = employee_to_schema(employee)

    assert result.id == "i.ivanov"
    assert result.full_name == "Иванов Иван Иванович"
    assert result.access_status == AccessStatus.need_grant
    assert result.access_status_title == ACCESS_STATUS_TITLES[AccessStatus.need_grant]
    assert result.department_title == "ИТ-отдел"


def test_org_snapshot_schema_accepts_valid_employee():
    employee = OrgEmployeeSnapshot(
        id="i.ivanov",
        full_name="Иванов Иван Иванович",
        department_id="it",
        department_title="ИТ-отдел",
    )

    assert employee.is_active is True
    assert employee.position is None
    assert employee.email is None


@pytest.mark.parametrize(
    "payload",
    [
        {"id": "", "full_name": "Иванов", "department_id": "it", "department_title": "ИТ"},
        {"id": "i.ivanov", "full_name": "", "department_id": "it", "department_title": "ИТ"},
        {"id": "i.ivanov", "full_name": "Иванов", "department_id": "", "department_title": "ИТ"},
        {"id": "i.ivanov", "full_name": "Иванов", "department_id": "it", "department_title": ""},
    ],
)
def test_org_snapshot_schema_rejects_empty_required_fields(payload):
    with pytest.raises(ValueError):
        OrgEmployeeSnapshot(**payload)
