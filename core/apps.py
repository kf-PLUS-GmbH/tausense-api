from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        from django.contrib import admin

        from core.admin_branding import apply_admin_branding
        from core.admin_export import register_data_export_admin_urls
        from core.admin_performance import register_performance_admin_urls

        apply_admin_branding(admin.site)
        register_performance_admin_urls()
        register_data_export_admin_urls()
