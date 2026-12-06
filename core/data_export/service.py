from dataclasses import dataclass

from django.contrib.auth.models import User

from core.data_export.collect import collect_packages
from core.data_export.constants import EXPORT_FORMAT_CSV, EXPORT_FORMAT_PDF, EXPORT_FORMAT_XLSX
from core.data_export.options import ExportOptions
from core.data_export.pdf import build_pdf_report
from core.data_export.writers import (
    single_file_response_payload,
    write_csv_zip,
    write_xlsx_workbook,
)
from core.models import ExportLog


@dataclass
class StaffExportResult:
    content: bytes
    filename: str
    content_type: str
    log: ExportLog


def build_staff_export(*, options: ExportOptions, staff_user: User) -> StaffExportResult:
    sheets, meta = collect_packages(options)
    meta['staff_username'] = staff_user.get_username()

    csv_bytes = write_csv_zip(sheets) if EXPORT_FORMAT_CSV in options.formats else None
    xlsx_bytes = write_xlsx_workbook(sheets) if EXPORT_FORMAT_XLSX in options.formats else None
    pdf_bytes = (
        build_pdf_report(meta=meta, sheets_map=sheets, staff_username=staff_user.get_username())
        if EXPORT_FORMAT_PDF in options.formats
        else None
    )

    content, filename, content_type = single_file_response_payload(
        formats=options.formats,
        csv_bytes=csv_bytes,
        xlsx_bytes=xlsx_bytes,
        pdf_bytes=pdf_bytes,
    )

    row_counts = meta.get('row_counts') or {}
    log = ExportLog.objects.create(
        staff_user=staff_user,
        packages=options.packages,
        formats=options.formats,
        filters=meta.get('filters') or {},
        row_counts=row_counts,
        file_size_bytes=len(content),
        filename=filename,
        success=True,
    )

    return StaffExportResult(
        content=content,
        filename=filename,
        content_type=content_type,
        log=log,
    )