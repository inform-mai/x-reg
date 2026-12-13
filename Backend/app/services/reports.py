from app.db.repo import ReportRepo
from app.services.pdf import PdfReportRenderer

from datetime import date
import logging

logger = logging.getLogger(__name__)


class ReportService:
    def __init__(self, db):
        self.db = db
        self.repo = ReportRepo(db)

    def create_report(self, mode, comment, user):
        logger.info(f"Initiating report creation: mode='{mode.value}', user_id={user.id}, comment='{comment}'")

        employees = self.repo.employees_for_report(mode)
        logger.debug(f"Found {len(employees)} employees to include in the report")

        file_name = f"Приложение к письму в 12 Центр_{date.today()}"
        logger.debug(f"Generated target file name: '{file_name}'")

        report = self.repo.create_with_items(
            mode=mode,
            comment=comment,
            file_name=file_name,
            user_id=user.id,
            employees=employees
        )
        logger.info(f"Successfully created report with ID: {report.id}")
        return report

    def render_pdf(self, report):
        logger.info(f"Starting PDF rendering for report ID: {report.id}")
        renderer = PdfReportRenderer()
        pdf_bytes = renderer.render(report)
        logger.info(f"Successfully rendered PDF for report ID: {report.id}. Size: {len(pdf_bytes)} bytes")
        return pdf_bytes
