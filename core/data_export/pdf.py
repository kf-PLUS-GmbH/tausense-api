import io
from html import escape

from django.template.loader import render_to_string

from core.data_export.constants import PDF_TABLE_ROW_LIMIT
from core.data_export.options import PackageSheet


def build_pdf_report(
    *,
    meta: dict,
    sheets_map: dict,
    staff_username: str,
) -> bytes:
    sections = _build_pdf_sections(sheets_map, meta)
    context = {
        'meta': meta,
        'staff_username': staff_username,
        'sections': sections,
    }
    html = render_to_string('admin/export/pdf_report.html', context)

    try:
        from weasyprint import HTML

        return HTML(string=html, base_url=None).write_pdf()
    except Exception:
        try:
            return _reportlab_fallback(html=html, context=context)
        except ImportError as exc:
            raise ImportError(
                'PDF-Export benötigt reportlab (und optional weasyprint). '
                'Im Server-venv: ./venv/bin/pip install reportlab weasyprint'
            ) from exc


def _build_pdf_sections(sheets_map: dict, meta: dict) -> list[dict]:
    sections: list[dict] = []
    readings_summary = meta.get('readings')

    if readings_summary:
        counts = readings_summary.get('status_counts') or {}
        total = readings_summary.get('reading_rows') or 0
        sum_counts = sum(counts.values()) or 1
        timeline = []
        status_de = {
            'green': 'grün',
            'yellow': 'gelb',
            'orange': 'orange',
            'red': 'rot',
        }
        for status in ('green', 'yellow', 'orange', 'red'):
            count = counts.get(status, 0)
            if count:
                timeline.append(
                    {
                        'status': status,
                        'label': status_de.get(status, status),
                        'count': count,
                        'pct': 100.0 * count / sum_counts,
                    }
                )
        sections.append(
            {
                'title': 'Messverlauf – Warnstufen im Zeitraum',
                'type': 'kpi',
                'timeline': timeline,
                'items': [
                    ('Messpunkte', str(total)),
                    ('Grün', str(counts.get('green', 0))),
                    ('Gelb', str(counts.get('yellow', 0))),
                    ('Orange', str(counts.get('orange', 0))),
                    ('Rot', str(counts.get('red', 0))),
                ],
                'note': readings_summary.get('truncated')
                and f'Nur die ersten {total} Zeilen in Excel/CSV. PDF zeigt einen Auszug.'
                or '',
            }
        )

    for value in sheets_map.values():
        sheet_list = value if isinstance(value, list) else [value]
        for sheet in sheet_list:
            sections.append(_section_for_sheet(sheet))

    return sections


def _section_for_sheet(sheet: PackageSheet) -> dict:
    headers, all_rows = sheet.pdf_table()
    display_rows = all_rows[:PDF_TABLE_ROW_LIMIT]
    truncated = len(all_rows) > PDF_TABLE_ROW_LIMIT
    landscape = sheet.pdf_landscape or len(headers) > 5
    return {
        'title': sheet.title,
        'type': 'table',
        'headers': headers,
        'rows': display_rows,
        'row_count': len(all_rows),
        'truncated': truncated,
        'landscape': landscape,
    }


def _reportlab_fallback(*, html: str, context: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    page = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ExportTitle',
        parent=styles['Heading1'],
        textColor=colors.HexColor('#003871'),
        spaceAfter=12,
    )
    story = []
    story.append(Paragraph('TauSense · Datenauskunft', title_style))
    story.append(
        Paragraph(
            f'Erstellt von <b>{escape(context["staff_username"])}</b>',
            styles['Normal'],
        )
    )
    for label, value in context['meta'].get('filter_rows') or []:
        story.append(Paragraph(f'<b>{escape(label)}:</b> {escape(str(value))}', styles['Normal']))
    story.append(Spacer(1, 0.4 * cm))

    for section in context['sections']:
        if section['type'] == 'kpi':
            story.append(Paragraph(escape(section['title']), styles['Heading2']))
            for label, value in section.get('items', []):
                story.append(Paragraph(f'<b>{escape(label)}:</b> {escape(value)}', styles['Normal']))
            if section.get('note'):
                story.append(Paragraph(escape(section['note']), styles['Italic']))
            story.append(Spacer(1, 0.25 * cm))
            continue

        if section['type'] != 'table':
            continue

        headers = section['headers']
        rows = section['rows'][:35]
        usable = page[0] - 2.4 * cm
        col_count = max(len(headers), 1)
        col_width = usable / col_count

        story.append(Paragraph(escape(section['title']), styles['Heading2']))
        table_data = [headers] + [[str(cell) if cell is not None else '' for cell in row] for row in rows]
        table = Table(table_data, colWidths=[col_width] * col_count, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003871')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('FONTSIZE', (0, 0), (-1, -1), 6 if section.get('landscape') else 7),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#d8e2ec')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f8fc')]),
                ]
            )
        )
        story.append(table)
        if section.get('truncated'):
            story.append(
                Paragraph(
                    f'… {section["row_count"]} Zeilen gesamt (Vollständig in Excel).',
                    styles['Italic'],
                )
            )
        story.append(Spacer(1, 0.35 * cm))

    doc.build(story)
    return buffer.getvalue()