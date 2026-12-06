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
        return _reportlab_fallback(html=html, context=context)


def _build_pdf_sections(sheets_map: dict, meta: dict) -> list[dict]:
    sections: list[dict] = []
    readings_summary = meta.get('readings')

    if readings_summary:
        counts = readings_summary.get('status_counts') or {}
        total = readings_summary.get('reading_rows') or 0
        sum_counts = sum(counts.values()) or 1
        timeline = []
        for status in ('green', 'yellow', 'orange', 'red'):
            count = counts.get(status, 0)
            if count:
                timeline.append(
                    {
                        'status': status,
                        'count': count,
                        'pct': 100.0 * count / sum_counts,
                    }
                )
        sections.append(
            {
                'title': 'Messhistorie – Warnstufen (Übersicht)',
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
                and f'Nur die ersten {total} Zeilen exportiert (Limit). Vollständige Daten in CSV/XLSX.'
                or '',
            }
        )

    for key, value in sheets_map.items():
        sheet_list = value if isinstance(value, list) else [value]
        for sheet in sheet_list:
            sections.append(_section_for_sheet(sheet))

    return sections


def _section_for_sheet(sheet: PackageSheet) -> dict:
    display_rows = sheet.rows[:PDF_TABLE_ROW_LIMIT]
    truncated = len(sheet.rows) > PDF_TABLE_ROW_LIMIT
    return {
        'title': sheet.name.replace('_', ' ').title(),
        'type': 'table',
        'headers': sheet.headers,
        'rows': display_rows,
        'row_count': len(sheet.rows),
        'truncated': truncated,
    }


def _reportlab_fallback(*, html: str, context: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ExportTitle',
        parent=styles['Heading1'],
        textColor=colors.HexColor('#003871'),
        spaceAfter=12,
    )
    story = []
    story.append(Paragraph('TauSense Datenexport', title_style))
    story.append(
        Paragraph(
            f'Erstellt von <b>{escape(context["staff_username"])}</b> · '
            f'{escape(context["meta"].get("generated_at", ""))}',
            styles['Normal'],
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    for section in context['sections']:
        story.append(Paragraph(escape(section['title']), styles['Heading2']))
        if section['type'] == 'kpi':
            for label, value in section.get('items', []):
                story.append(Paragraph(f'<b>{escape(label)}:</b> {escape(value)}', styles['Normal']))
            if section.get('note'):
                story.append(Paragraph(escape(section['note']), styles['Italic']))
        elif section['type'] == 'table':
            table_data = [section['headers']] + [
                [str(cell) if cell is not None else '' for cell in row]
                for row in section['rows'][:30]
            ]
            table = Table(table_data, repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003871')),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('FONTSIZE', (0, 0), (-1, -1), 7),
                        ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#d8e2ec')),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f8fc')]),
                    ]
                )
            )
            story.append(table)
            if section.get('truncated'):
                story.append(
                    Paragraph(
                        f'… {section["row_count"]} Zeilen gesamt (PDF-Auszug).',
                        styles['Italic'],
                    )
                )
        story.append(Spacer(1, 0.3 * cm))

    doc.build(story)
    return buffer.getvalue()