import logging

from django.contrib import admin, messages
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import path

from core.data_export.forms import StaffDataExportForm
from core.data_export.service import build_staff_export
from core.roles import user_can_run_data_export

logger = logging.getLogger(__name__)


def data_export_view(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return admin.site.login(request)

    if not user_can_run_data_export(request.user):
        return HttpResponse('Keine Berechtigung für Datenexport.', status=403)

    error = None
    form = StaffDataExportForm(request.POST or None)

    if request.method == 'POST':
        if not form.is_valid():
            logger.warning(
                'Data export form invalid for user=%s errors=%s',
                request.user.get_username(),
                form.errors.as_json(),
            )
            messages.error(
                request,
                'Export nicht gestartet: Bitte rot markierte Felder prüfen '
                '(häufig Datum/Zeit-Format).',
            )
        else:
            try:
                result = build_staff_export(
                    options=form.to_export_options(),
                    staff_user=request.user,
                )
            except Exception as exc:
                logger.exception('Data export failed for user=%s', request.user.get_username())
                error = str(exc)
                messages.error(request, f'Export fehlgeschlagen: {exc}')
            else:
                logger.info(
                    'Data export OK user=%s file=%s bytes=%s',
                    request.user.get_username(),
                    result.filename,
                    len(result.content),
                )
                response = HttpResponse(result.content, content_type=result.content_type)
                response['Content-Disposition'] = (
                    f'attachment; filename="{result.filename}"'
                )
                response['Content-Length'] = len(result.content)
                response['Cache-Control'] = 'no-store'
                return response

    context = {
        **admin.site.each_context(request),
        'title': 'Datenexport',
        'form': form,
        'error': error,
    }
    return render(request, 'admin/export/data_export.html', context)


def register_data_export_admin_urls():
    previous_get_urls = admin.site.get_urls

    def get_urls():
        custom = [
            path(
                'core/data-export/',
                admin.site.admin_view(data_export_view),
                name='core_data_export',
            ),
        ]
        return custom + previous_get_urls()

    admin.site.get_urls = get_urls