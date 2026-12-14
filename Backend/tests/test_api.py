from uuid import uuid4


def test_list_employees_returns_items_and_status_counts(client, seeded_employees):
    response = client.get("/api/v1/employees")

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 4
    assert body["counts_by_status"] == {
        "actual": 1,
        "need_grant": 1,
        "need_revoke": 1,
        "revoked": 1,
    }


def test_list_employees_filters_by_status(client, seeded_employees):
    response = client.get("/api/v1/employees", params={"access_status": "need_grant"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == ["p.petrov"]


def test_list_employees_searches_by_name(client, seeded_employees):
    response = client.get("/api/v1/employees", params={"q": "Сидорова"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == ["s.sidorova"]


def test_list_employees_rejects_unknown_status(client):
    response = client.get("/api/v1/employees", params={"access_status": "unknown"})

    assert response.status_code == 422


def test_blacklist_and_restore_employee(client, db_session, seeded_employees):
    blacklist_response = client.post(
        "/api/v1/employees/p.petrov/blacklist",
        json={"reason": "Тестовая причина"},
    )

    assert blacklist_response.status_code == 204
    from app.db.models import Blacklist, Employee

    employee = db_session.get(Employee, "p.petrov")
    db_session.refresh(employee)
    blacklist_entry = db_session.query(Blacklist).filter_by(employee_id="p.petrov").one()
    assert employee.access_status.value == "blacklisted"
    assert blacklist_entry.reason == "Тестовая причина"

    restore_response = client.post("/api/v1/employees/p.petrov/restore")

    assert restore_response.status_code == 204
    db_session.refresh(employee)
    assert employee.access_status.value == "need_grant"
    assert db_session.query(Blacklist).filter_by(employee_id="p.petrov").count() == 0


def test_blacklist_unknown_employee_returns_404(client):
    response = client.post("/api/v1/employees/missing/blacklist", json={"reason": "test"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Employee not found"}


def test_restore_unknown_employee_returns_404(client):
    response = client.post("/api/v1/employees/missing/restore")

    assert response.status_code == 404
    assert response.json() == {"detail": "Employee not found"}


def test_snapshot_creates_new_employee_and_department(client, db_session):
    payload = [
        {
            "id": "new.employee",
            "full_name": "Новый Сотрудник",
            "position": "Инженер",
            "department_id": "engineering",
            "department_title": "Разработка",
        }
    ]

    response = client.post("/api/v1/org-structure/snapshot", json=payload)

    assert response.status_code == 200
    assert response.json() == {"created": 1, "updated": 0, "marked_revoke": 0}

    from app.db.models import Department, Employee

    employee = db_session.get(Employee, "new.employee")
    department = db_session.get(Department, "engineering")
    assert employee is not None
    assert employee.access_status.value == "need_grant"
    assert department.title == "Разработка"


def test_empty_snapshot_does_not_change_database(client, db_session, seeded_employees):
    response = client.post("/api/v1/org-structure/snapshot", json=[])

    assert response.status_code == 200
    assert response.json() == {"created": 0, "updated": 0, "marked_revoke": 0}
    assert db_session.query(type(seeded_employees[0])).count() == 4


def test_snapshot_rejects_invalid_employee_data(client):
    response = client.post(
        "/api/v1/org-structure/snapshot",
        json=[{"id": "", "full_name": "Иванов", "department_id": "it", "department_title": "ИТ"}],
    )

    assert response.status_code == 422


def test_create_report_and_get_report_details(client, seeded_employees):
    create_response = client.post(
        "/api/v1/reports",
        json={"mode": "changes_only", "comment": "Проверочная выгрузка"},
    )

    assert create_response.status_code == 200
    report = create_response.json()
    assert report["employee_count"] == 2
    report_id = report["id"]

    details_response = client.get(f"/api/v1/reports/{report_id}")

    assert details_response.status_code == 200
    details = details_response.json()
    assert details["comment"] == "Проверочная выгрузка"
    assert len(details["items"]) == 2
    assert {item["action"] for item in details["items"]} == {"grant", "revoke"}


def test_list_reports_returns_created_report(client, seeded_employees):
    create_response = client.post("/api/v1/reports", json={"mode": "full"})
    assert create_response.status_code == 200

    response = client.get("/api/v1/reports")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == create_response.json()["id"]


def test_missing_report_returns_404(client):
    response = client.get(f"/api/v1/reports/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Report not found"}


def test_report_download_returns_pdf(client, seeded_employees):
    create_response = client.post("/api/v1/reports", json={"mode": "full"})
    report_id = create_response.json()["id"]

    response = client.get(f"/api/v1/reports/{report_id}/download")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_snapshot_marks_missing_active_employee_for_revoke(client, db_session, seeded_employees):
    from app.db.models import AccessStatus, Employee

    db_session.add(
        Employee(
            id="missing.actual",
            full_name="Сотрудник вне снимка",
            is_active=True,
            access_status=AccessStatus.actual,
            department_id="it",
        )
    )
    db_session.commit()

    response = client.post(
        "/api/v1/org-structure/snapshot",
        json=[
            {
                "id": "i.ivanov",
                "full_name": "Иванов Иван Иванович",
                "position": "Разработчик",
                "email": "ivanov@example.local",
                "is_active": True,
                "department_id": "it",
                "department_title": "ИТ-отдел",
            }
        ],
    )

    assert response.status_code == 200
    assert response.json()["marked_revoke"] == 1

    employee = db_session.get(Employee, "i.ivanov")
    db_session.refresh(employee)
    assert employee.access_status == AccessStatus.actual
    missing_employee = db_session.get(Employee, "missing.actual")
    db_session.refresh(missing_employee)
    assert missing_employee.access_status == AccessStatus.need_revoke


def test_org_structure_sync_failure_returns_503(client, monkeypatch):
    from app.api import routes
    from app.services.errors import OrgStructureClientError

    class FailingOrgStructureClient:
        def __init__(self, settings):
            self.settings = settings

        def fetch_snapshot(self):
            raise OrgStructureClientError("Сервис оргструктуры недоступен")

    monkeypatch.setattr(routes, "OrgStructureClient", FailingOrgStructureClient)

    response = client.post("/api/v1/org-structure/sync")

    assert response.status_code == 503
    assert response.json() == {"detail": "Сервис оргструктуры недоступен"}


def test_pdf_render_failure_returns_503(client, seeded_employees, monkeypatch):
    from app.api.routes import ReportService
    from app.services.errors import PdfRenderError

    create_response = client.post("/api/v1/reports", json={"mode": "full"})
    report_id = create_response.json()["id"]

    def fail_render(self, report):
        raise PdfRenderError("Не удалось сформировать PDF")

    monkeypatch.setattr(ReportService, "render_pdf", fail_render)

    response = client.get(f"/api/v1/reports/{report_id}/download")

    assert response.status_code == 503
    assert response.json() == {"detail": "Не удалось сформировать PDF"}
