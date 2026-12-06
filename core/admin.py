from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as DjangoGroupAdmin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group, User
from django.shortcuts import redirect
from django.urls import reverse

from core.admin_mixins import TauSenseModelAdmin
from core.models import AppMaintenanceSettings, ExportLog

admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser


@admin.register(Group)
class GroupAdmin(DjangoGroupAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser


@admin.register(AppMaintenanceSettings)
class AppMaintenanceSettingsAdmin(TauSenseModelAdmin):
    list_display = ('enabled', 'title', 'starts_at', 'ends_at', 'updated_at')
    fieldsets = (
        (
            None,
            {
                'description': (
                    'Steuert einen Hinweis in der mobilen App (nicht die Einzel-Sensor-Wartung). '
                    '„Aktiv“ schaltet den Hinweis ein; optional mit Start- und Endzeit.'
                ),
                'fields': ('enabled', 'title', 'message', 'starts_at', 'ends_at', 'updated_at'),
            },
        ),
    )
    readonly_fields = ('updated_at',)

    def has_add_permission(self, request):
        if AppMaintenanceSettings.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = AppMaintenanceSettings.load()
        return redirect(
            reverse('admin:core_appmaintenancesettings_change', args=[obj.pk]),
        )


def _exportlog_table_exists() -> bool:
    from django.db import connection

    return ExportLog._meta.db_table in connection.introspection.table_names()


@admin.register(ExportLog)
class ExportLogAdmin(TauSenseModelAdmin):
    list_display = (
        'created_at',
        'staff_user',
        'filename',
        'file_size_display',
        'success',
        'package_summary',
    )
    list_filter = ('success', 'created_at')
    search_fields = ('staff_user__username', 'filename', 'filters')
    readonly_fields = (
        'staff_user',
        'created_at',
        'packages',
        'formats',
        'filters',
        'row_counts',
        'file_size_bytes',
        'filename',
        'success',
        'error_message',
    )

    @admin.display(description='Größe')
    def file_size_display(self, obj: ExportLog) -> str:
        if obj.file_size_bytes < 1024:
            return f'{obj.file_size_bytes} B'
        if obj.file_size_bytes < 1024 * 1024:
            return f'{obj.file_size_bytes / 1024:.1f} KiB'
        return f'{obj.file_size_bytes / (1024 * 1024):.2f} MiB'

    @admin.display(description='Pakete')
    def package_summary(self, obj: ExportLog) -> str:
        packages = obj.packages or []
        return ', '.join(packages[:4]) + ('…' if len(packages) > 4 else '')

    def has_module_permission(self, request):
        if not _exportlog_table_exists():
            return False
        return super().has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
