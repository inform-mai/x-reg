import logging

from app.api.schemas import OrgEmployeeSnapshot, SyncResult
from app.db.models import AccessStatus, Employee
from app.db.repo import EmployeeRepo, utc_now


logger = logging.getLogger(__name__)

SNAPSHOT_FIELDS = ("full_name", "position", "phone", "email", "is_active", "department_id")


class OrgStructureSyncService:
    def __init__(self, db):
        self.db = db
        self.repo = EmployeeRepo(db)

    def apply_snapshot(self, employees: list[OrgEmployeeSnapshot]) -> SyncResult:
        logger.info("Start saving the downloaded data to the database...")
        if not employees:
            logger.warning("Empty org snapshot received, nothing changed")
            return SyncResult(created=0, updated=0, marked_revoke=0)

        snapshot = {item.id: item for item in employees}

        synced_dep = synced_items = created = updated = marked_revoke = 0
        now = utc_now()

        departments = {item.department_id: item.department_title for item in snapshot.values()}
        cnt_departments = len(departments.items())
        for department_id, title in departments.items():
            logger.info(f"Syncing departments: {synced_dep + 1}/{cnt_departments}")
            self.repo.upsert_department(department_id, title)
            synced_dep += 1
        self.db.flush()

        cnt_items = len(snapshot)
        for item in snapshot.values():
            employee = self.db.get(Employee, item.id)
            logger.info(f"Syncing employees: {synced_items + 1}/{cnt_items}")
            if employee is None:
                logger.info(f"Adding new employee '{item.id}'")
                self.db.add(
                    Employee(
                        id=item.id,
                        full_name=item.full_name,
                        position=item.position,
                        phone=item.phone,
                        email=item.email,
                        is_active=item.is_active,
                        department_id=item.department_id,
                        access_status=AccessStatus.need_grant if item.is_active else AccessStatus.revoked,
                        created=now,
                        updated=now,
                    )
                )
                created += 1
                continue

            changed = False
            for field in SNAPSHOT_FIELDS:
                new_value = getattr(item, field)
                if getattr(employee, field) != new_value:
                    logger.info(f"Updating field '{field}' of employee '{employee.id}'")
                    setattr(employee, field, new_value)
                    changed = True

            new_status = self._next_status(employee.access_status, item.is_active)
            if new_status != employee.access_status:
                logger.info(f"Status of employee '{employee.id}' '{employee.access_status.value}' updated to '{new_status.value}'")
                employee.access_status = new_status
                changed = True

            if changed:
                employee.updated = now
                updated += 1

            synced_items += 1

        for employee in self.repo.employees_missing_from_snapshot(list(snapshot)):
            logger.warning(
                f"Employee '{employee.id}' does not appearing in snapshot, his status forms to not active"
            )
            employee.is_active = False
            employee.updated = now
            if employee.access_status == AccessStatus.actual:
                employee.access_status = AccessStatus.need_revoke
                marked_revoke += 1
            elif employee.access_status == AccessStatus.need_grant:
                employee.access_status = AccessStatus.revoked

        self.db.commit()

        logger.info(
            "Org snapshot applied: %s employees, created=%s, updated=%s, marked_revoke=%s",
            len(snapshot), created, updated, marked_revoke,
        )
        return SyncResult(created=created, updated=updated, marked_revoke=marked_revoke)

    @staticmethod
    def _next_status(current: AccessStatus, is_active: bool) -> AccessStatus:
        if current == AccessStatus.blacklisted:
            return current
        if is_active:
            if current == AccessStatus.revoked:
                return AccessStatus.need_grant
            if current == AccessStatus.need_revoke:
                return AccessStatus.actual
            return current
        if current == AccessStatus.actual:
            return AccessStatus.need_revoke
        if current == AccessStatus.need_grant:
            return AccessStatus.revoked
        return current
