import csv
import io
import zipfile
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from core.data_export.options import PackageSheet


def _flatten_sheets(sheets_map: dict) -> list[PackageSheet]:
    flat: list[PackageSheet] = []
    for value in sheets_map.values():
        if isinstance(value, list):
            flat.extend(value)
        else:
            flat.append(value)
    return flat


def write_csv_zip(sheets_map: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for sheet in _flatten_sheets(sheets_map):
            text = io.StringIO()
            writer = csv.writer(text, delimiter=';', lineterminator='\n')
            writer.writerow(sheet.headers)
            for row in sheet.rows:
                writer.writerow(row)
            safe_name = sheet.name or 'export'
            archive.writestr(f'{safe_name}.csv', text.getvalue())
        archive.writestr(
            'README.txt',
            'TauSense Datenexport – CSV (Semikolon). Zeitzonen in ISO-8601 (UTC).\n',
        )
    return buffer.getvalue()


def write_xlsx_workbook(sheets_map: dict) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)

    for sheet in _flatten_sheets(sheets_map):
        ws = workbook.create_sheet(title=(sheet.title or sheet.name)[:31])
        ws.append(sheet.headers)
        for row in sheet.rows:
            ws.append([_cell_value(cell) for cell in row])
        _autosize_columns(ws, sheet.headers, sheet.rows)

    meta = workbook.create_sheet(title='export_info', index=0)
    meta.append(['TauSense Datenexport'])
    meta.append(['Hinweis', 'Weitere Tabellenblätter enthalten die gewählten Datenpakete.'])

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _cell_value(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'ja' if value else 'nein'
    return value


def _autosize_columns(ws, headers: list, rows: list[list], max_width: int = 48) -> None:
    for column_index, header in enumerate(headers, start=1):
        letter = get_column_letter(column_index)
        best = len(str(header))
        for row in rows[:200]:
            if column_index - 1 < len(row):
                best = max(best, len(str(row[column_index - 1])))
        ws.column_dimensions[letter].width = min(max_width, best + 2)


def write_zip_bundle(*, csv_bytes: bytes | None, xlsx_bytes: bytes | None, pdf_bytes: bytes | None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        if csv_bytes:
            with zipfile.ZipFile(io.BytesIO(csv_bytes)) as inner:
                for name in inner.namelist():
                    archive.writestr(f'csv/{name}', inner.read(name))
        if xlsx_bytes:
            archive.writestr('tausense-export.xlsx', xlsx_bytes)
        if pdf_bytes:
            archive.writestr('tausense-bericht.pdf', pdf_bytes)
        archive.writestr(
            'README.txt',
            'TauSense Exportarchiv\n'
            '- tausense-bericht.pdf (sofern gewählt)\n'
            '- tausense-export.xlsx (sofern gewählt)\n'
            '- csv/ (sofern gewählt)\n',
        )
    return buffer.getvalue()


def single_file_response_payload(
    *,
    formats: list[str],
    csv_bytes: bytes | None,
    xlsx_bytes: bytes | None,
    pdf_bytes: bytes | None,
) -> tuple[bytes, str, str]:
    """Return content, filename, content_type."""
    chosen = set(formats)
    if chosen == {'pdf'} and pdf_bytes:
        return pdf_bytes, 'tausense-bericht.pdf', 'application/pdf'
    if chosen == {'xlsx'} and xlsx_bytes:
        return (
            xlsx_bytes,
            'tausense-export.xlsx',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
    if chosen == {'csv'} and csv_bytes:
        return csv_bytes, 'tausense-export-csv.zip', 'application/zip'

    bundle = write_zip_bundle(csv_bytes=csv_bytes, xlsx_bytes=xlsx_bytes, pdf_bytes=pdf_bytes)
    return bundle, 'tausense-export.zip', 'application/zip'