from __future__ import annotations

import uuid
import logging
from datetime import datetime, timezone
from sqlalchemy import func, select, true
from sqlalchemy.orm import joinedload, selectinload

from app.db.models import (
    AccessStatus,
    Blacklist,
    Department,
    Employee,
    Report,
    ReportAction,
    ReportItem,
    ReportMode,
    User,
)
from app.services.errors import ValidationError


logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(timezone.utc)


class UserRepo:
    def __init__(self, db):
        self.db = db

    def get_or_create_dev_user(self, email, full_name):
        logger.debug(f"Fetching or creating dev user with email: {email}")
        user = self.db.scalar(select(User).where(User.email == email))
        if user:
            logger.info(f"Found existing dev user: {user.email} (ID: {user.id})")
            return user

        logger.info(f"Creating new dev user: {full_name} <{email}>")
        user = User(
            full_name=full_name,
            email=email,
            is_active=True,
            password="temp012"  # Временный пароль, юзер поменяет его при первом входе
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        logger.info(f"Successfully created dev user with ID: {user.id}")
        return user

    def authenticate(self, email, password):
        logger.debug(f"Authenticating user with email: {email}")
        user = self.db.scalar(select(User).where(User.email == email))

        if not user:
            logger.warning(f"User not found: {email}")
            raise ValidationError("User not found")

        if user.password != password:
            logger.warning(f"Invalid password for user: {email}")
            raise ValidationError("Invalid password")

        if not user.is_active:
            raise ValidationError("User is deactivated")

        token = str(uuid.uuid4())
        user.session_token = token
        self.db.commit()
        self.db.refresh(user)

        logger.info(f"User {email} authenticated successfully")
        return user, token

    def change_password(self, user, old_password, new_password):
        if user.password != old_password:
            raise ValidationError("Invalid old password")

        if not new_password or len(new_password) < 5:
            raise ValidationError("Password must be at least 5 characters")

        user.password = new_password
        self.db.commit()
        logger.info(f"Password changed for user {user.email}")

    def logout(self, user):
        logger.info(f"Logging out user: {user.email}")
        user.session_token = None
        self.db.commit()


class EmployeeRepo:
    def __init__(self, db):
        self.db = db

    def list(self, status=None, q=None):
        logger.debug(f"Listing employees with status={status}, query='{q}'")
        query = select(Employee).options(joinedload(Employee.department)).order_by(Employee.full_name)
        if status is not None:
            query = query.where(Employee.access_status == status)
        if q:
            pattern = f"%{q.strip()}%"
            query = query.where(
                Employee.full_name.ilike(pattern)
                | Employee.id.ilike(pattern)
                | Employee.email.ilike(pattern)
            )
        employees = list(self.db.scalars(query).all())
        logger.debug(f"Found {len(employees)} employees matching criterion")
        return employees

    def counts_by_status(self):
        logger.debug("Fetching employee counts by access status")
        counts = dict(
            self.db.execute(
                select(Employee.access_status, func.count(Employee.id)).group_by(Employee.access_status)
            ).all()
        )
        logger.debug(f"Employee counts by status: {counts}")
        return counts

    def get(self, employee_id):
        logger.debug(f"Fetching employee details for ID: {employee_id}")
        employee = self.db.scalar(
            select(Employee)
            .options(joinedload(Employee.department), joinedload(Employee.blacklist_entry))
            .where(Employee.id == employee_id)
        )
        if not employee:
            logger.warning(f"Employee with ID {employee_id} not found")
        return employee

    def upsert_department(self, department_id, title):
        logger.debug(f"Upsert department: ID={department_id}, Title='{title}'")
        department = self.db.get(Department, department_id)
        if department is None:
            logger.info(f"Creating new department: ID={department_id}, Title='{title}'")
            department = Department(id=department_id, title=title)
            self.db.add(department)
        else:
            logger.info(f"Updating existing department: ID={department_id}, New Title='{title}'")
            department.title = title
        return department

    def employees_missing_from_snapshot(self, incoming_ids):
        incoming_count = len(incoming_ids) if incoming_ids else 0
        logger.debug(f"Finding employees missing from snapshot. Incoming IDs count: {incoming_count}")
        condition = Employee.id.notin_(incoming_ids) if incoming_ids else true()
        missing_employees =  list(
            self.db.scalars(
                select(Employee).where(
                    Employee.is_active.is_(True),
                    condition,
                    Employee.access_status.not_in([AccessStatus.blacklisted, AccessStatus.revoked]),
                )
            ).all()
        )
        logger.info(f"Found {len(missing_employees)} active employees missing from snapshot")
        return missing_employees

    def set_blacklisted(self, employee, user_id, reason):
        logger.info(f"Blacklisting employee: ID={employee.id}, Name='{employee.full_name}', Reason='{reason}', By User ID={user_id}")
        employee.access_status = AccessStatus.blacklisted
        employee.updated = utc_now()
        if employee.blacklist_entry is None:
            logger.debug(f"Creating new blacklist entry for employee ID: {employee.id}")
            self.db.add(Blacklist(employee_id=employee.id, reason=reason or None, created_by=user_id))
        else:
            logger.debug(f"Updating existing blacklist entry for employee ID: {employee.id}")
            employee.blacklist_entry.reason = reason or employee.blacklist_entry.reason

    def restore_from_blacklist(self, employee: Employee) -> None:
        logger.info(f"Restoring employee from blacklist: ID={employee.id}, Name='{employee.full_name}'")
        if employee.blacklist_entry is not None:
            logger.debug(f"Deleting blacklist entry for employee ID: {employee.id}")
            self.db.delete(employee.blacklist_entry)

        access_status = AccessStatus.need_grant if employee.is_active else AccessStatus.need_revoke
        logger.debug(f"Setting employee ID {employee.id} access status to: {access_status.value}")
        employee.access_status = access_status
        employee.updated = utc_now()

    @staticmethod
    def grant_access(employee):
        if employee.access_status != AccessStatus.need_grant:
            raise ValidationError("Employee is not in 'need_grant' status")
        employee.access_status = AccessStatus.actual
        employee.is_active = True
        employee.updated = utc_now()

    @staticmethod
    def revoke_access(employee):
        if employee.access_status != AccessStatus.need_revoke:
            raise ValidationError("Employee is not in 'need_revoke' status")
        employee.access_status = AccessStatus.revoked
        employee.is_active = False
        employee.updated = utc_now()


class ReportRepo:
    def __init__(self, db):
        self.db = db

    def list(self):
        logger.debug("Fetching all reports ordered by creation date")
        reports = list(
            self.db.scalars(
                select(Report)
                .options(joinedload(Report.created_by_user))
                .order_by(Report.created_at.desc())
            ).all()
        )
        logger.debug(f"Found {len(reports)} reports")
        return reports

    def get_with_items(self, report_id):
        logger.debug(f"Fetching report with items for report ID: {report_id}")
        report = self.db.scalar(
            select(Report)
            .options(selectinload(Report.items), joinedload(Report.created_by_user))
            .where(Report.id == report_id)
        )
        if not report:
            logger.warning(f"Report with ID {report_id} not found")
        return report

    def employees_for_report(self, mode):
        logger.debug(f"Fetching employees for report mode: {mode.value}")
        statuses = [AccessStatus.need_grant, AccessStatus.need_revoke]
        if mode == ReportMode.full:
            statuses.append(AccessStatus.actual)

        employees = list(
            self.db.scalars(
                select(Employee)
                .options(joinedload(Employee.department))
                .where(Employee.access_status.in_(statuses))
                .order_by(Employee.full_name)
            ).all()
        )
        logger.debug(f"Found {len(employees)} employees for report mode '{mode.value}'")
        return employees

    def create_with_items(self, mode, comment, file_name, user_id, employees):
        logger.info(f"Creating new report: mode={mode.value}, file_name='{file_name}', employee_count={len(employees)}, created_by={user_id}")
        report = Report(
            mode=mode,
            comment=comment or None,
            file_name=file_name,
            employee_count=len(employees),
            created_by=user_id,
            created_at=utc_now(),
        )
        self.db.add(report)
        self.db.flush()

        status_to_action = {
            AccessStatus.actual: ReportAction.actual,
            AccessStatus.need_grant: ReportAction.grant,
            AccessStatus.need_revoke: ReportAction.revoke,
        }
        now = utc_now()
        grant_count = 0
        revoke_count = 0
        for employee in employees:
            action = status_to_action[employee.access_status]
            self.db.add(
                ReportItem(
                    report_id=report.id,
                    employee_id=employee.id,
                    action=action,
                    full_name=employee.full_name,
                    position=employee.position,
                    phone=employee.phone,
                    email=employee.email,
                    department_title=employee.department.title if employee.department else None,
                )
            )

            if action == ReportAction.grant:
                employee.access_status = AccessStatus.actual
                employee.is_active = True
                employee.updated = now
            elif action == ReportAction.revoke:
                employee.access_status = AccessStatus.revoked
                employee.is_active = False
                employee.updated = now

        self.db.flush()
        logger.info(f"Successfully created report ID: {report.id}. Processed: {grant_count} grants, {revoke_count} revokes.")
        return report
