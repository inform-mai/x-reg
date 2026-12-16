import logging
import uuid
from urllib.parse import quote
from sqlalchemy.orm import Session
from fastapi import APIRouter, Body, Depends, Path, Query, Response, status
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.db.session import get_session
from app.api.deps import get_current_user
from app.db.models import AccessStatus, User
from app.services.reports import ReportService
from app.db.repo import EmployeeRepo, ReportRepo, UserRepo
from app.services.org_structure import OrgStructureSyncService
from app.api.mappers import employee_to_schema, report_to_details, report_to_schema
from app.db.repo import EmployeeRepo, ReportRepo, UserRepo, utc_now
from app.db.repo import EmployeeRepo, ReportRepo, UserRepo, utc_now
from app.services.errors import (
    PdfRenderError,
    NotFoundError,
    OrgStructureError,
    ValidationError,
)
from app.api.schemas import (
    BlacklistRequest,
    EmployeeListResponse,
    OrgEmployeeSnapshot,
    ReportCreateRequest,
    ReportDetails,
    ReportRead,
    SyncResult,
    UserDetails,
    LoginResponse,
    LoginRequest,
    ChangePasswordRequest
)
from app.services.errors import (
    PdfRenderError,
    NotFoundError,
    OrgStructureError,
)


router = APIRouter(prefix="/api/v1")

logger = logging.getLogger(__name__)


@router.get("/employees")
def list_employees(
    access_status: AccessStatus | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> EmployeeListResponse:
    logger.info("Route 'list_employees' with HTTP method 'GET' processing...")
    repo = EmployeeRepo(db)
    return EmployeeListResponse(
        items=[employee_to_schema(employee) for employee in repo.list(status=access_status, q=q)],
        counts_by_status=repo.counts_by_status(),
    )


@router.post("/employees/{employee_id}/blacklist")
def blacklist_employee(
    employee_id: str = Path(),
    payload: BlacklistRequest = Body(default_factory=BlacklistRequest),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    logger.info("Route 'blacklist_employee' with HTTP method 'POST' processing...")
    repo = EmployeeRepo(db)
    employee = repo.get(employee_id)
    if employee is None:
        logger.warning(f"Employee with id {employee_id} not found")
        raise NotFoundError("Employee not found")

    repo.set_blacklisted(employee, current_user.id, payload.reason)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/employees/{employee_id}/restore")
def restore_employee(
    employee_id: str = Path(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    logger.info("Route 'restore_employee' with HTTP method 'POST' processing...")
    repo = EmployeeRepo(db)
    employee = repo.get(employee_id)
    if employee is None:
        logger.warning(f"Employee with id {employee_id} not found")
        raise NotFoundError("Employee not found")

    repo.restore_from_blacklist(employee)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/employees/{employee_id}/grant")
def grant_employee_access(
    employee_id: str = Path(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    logger.info("Route 'grant_employee_access' with HTTP method 'POST' processing...")
    repo = EmployeeRepo(db)
    employee = repo.get(employee_id)
    if employee is None:
        logger.warning(f"Employee with id {employee_id} not found")
        raise NotFoundError("Employee not found")

    if employee.access_status != AccessStatus.need_grant:
        raise ValidationError("Employee is not in 'need_grant' status")

    employee.access_status = AccessStatus.actual
    employee.is_active = True
    employee.updated = utc_now()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/employees/{employee_id}/revoke")
def revoke_employee_access(
    employee_id: str = Path(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    logger.info("Route 'revoke_employee_access' with HTTP method 'POST' processing...")
    repo = EmployeeRepo(db)
    employee = repo.get(employee_id)
    if employee is None:
        logger.warning(f"Employee with id {employee_id} not found")
        raise NotFoundError("Employee not found")

    if employee.access_status != AccessStatus.need_revoke:
        raise ValidationError("Employee is not in 'need_revoke' status")

    employee.access_status = AccessStatus.revoked
    employee.is_active = False
    employee.updated = utc_now()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/org-structure/snapshot")
def apply_manual_snapshot(
    employees: list[OrgEmployeeSnapshot],
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> SyncResult:
    logger.info("Route 'apply_manual_snapshot' with HTTP method 'POST' processing...")
    try:
        sync_result = OrgStructureSyncService(db).apply_snapshot(employees)
    except OrgStructureError as ex:
        logger.error(f"Error with saving snapshot: {str(ex)}")
        raise OrgStructureError(str(ex)) from ex
    return sync_result


@router.post("/reports")
def create_report(
    payload: ReportCreateRequest = Body(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ReportRead:
    logger.info("Route 'create_report' with HTTP method 'POST' processing...")
    report = ReportService(db).create_report(payload.mode, payload.comment, current_user)
    report = ReportRepo(db).get_with_items(report.id) or report
    return report_to_schema(report)


@router.get("/reports")
def list_reports(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[ReportRead]:
    logger.info("Route 'list_reports' with HTTP method 'GET' processing...")
    return [report_to_schema(report) for report in ReportRepo(db).list()]


@router.get("/reports/{report_id}")
def get_report(
    report_id: uuid.UUID = Path(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ReportDetails:
    logger.info("Route 'get_report' with HTTP method 'GET' processing...")
    report = ReportRepo(db).get_with_items(report_id)
    if report is None:
        logger.warning(f"Report with id {report_id} not found")
        raise NotFoundError("Report not found")
    return report_to_details(report)


@router.get("/reports/{report_id}/download",)
def download_report(
    report_id: uuid.UUID = Path(),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    logger.info("Route 'download_report' with HTTP method 'GET' processing...")
    report = ReportRepo(db).get_with_items(report_id)
    if report is None:
        logger.warning(f"Report with id {report_id} not found")
        raise NotFoundError("Report not found")
    try:
        content = ReportService(db).render_pdf(report)
    except PdfRenderError as ex:
        logger.error(f"Error with downloading report: {str(ex)}")
        raise PdfRenderError(str(ex)) from ex
    safe_filename = quote(report.file_name.encode('utf-8'))

    return StreamingResponse(
        content=iter([content]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={safe_filename}"
        }
    )


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user)
) -> UserDetails:
    return UserDetails(
        id=str(current_user.id),
        full_name=current_user.full_name,
        email=current_user.email,
        is_active=current_user.is_active,
    )


@router.post("/auth/init")
def init_dev_user(
    db: Session = Depends(get_session),
    settings=Depends(get_settings)
):
    """Создаёт первого юзера из .env (вызывается один раз при самом первом запуске)
    Можно страницу не делать"""
    user = UserRepo(db).get_or_create_dev_user(settings.dev_user_email, settings.dev_user_full_name)
    return {"message": "Dev user initialized", "user_id": str(user.id)}


@router.post("/auth/login")
def login(
        payload: LoginRequest,
        db: Session = Depends(get_session)
) -> LoginResponse:
    """Логин по email и паролю, тут надо бы страничку"""
    user, token = UserRepo(db).authenticate(payload.email, payload.password)
    return LoginResponse(token=token, user_id=str(user.id), full_name=user.full_name)


@router.post("/me/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Смена пароля на страничке Профиль"""
    UserRepo(db).change_password(current_user, payload.old_password, payload.new_password)
    return {"message": "Password changed"}


@router.post("/auth/logout")
def logout(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Выход из системы (ликвидация токена)"""
    UserRepo(db).logout(current_user)
    return {"message": "Logout out of the system"}
