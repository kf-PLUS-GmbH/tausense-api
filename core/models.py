from django.db import models
from django.utils.translation import gettext_lazy as _


class AppMaintenanceSettings(models.Model):
    """
    Singleton (always pk=1): global maintenance / info banner for the mobile app.
    """

    SINGLETON_PK = 1

    enabled = models.BooleanField(
        default=False,
        help_text=_('When on, the app shows the maintenance banner (subject to schedule below).'),
    )
    title = models.CharField(
        max_length=120,
        default='Wartungsarbeiten',
        help_text=_('Short headline in the app (e.g. “App in Wartung”).'),
    )
    message = models.TextField(
        blank=True,
        help_text=_('Longer explanation for users (German).'),
    )
    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_('Optional: banner becomes active from this time (UTC stored, shown local in API).'),
    )
    ends_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_('Optional: banner ends after this time; leave empty for open-ended.'),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('App-Wartungshinweis')
        verbose_name_plural = _('App-Wartungshinweis')

    def save(self, *args, **kwargs):
        self.pk = self.SINGLETON_PK
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> 'AppMaintenanceSettings':
        obj, _ = cls.objects.get_or_create(pk=cls.SINGLETON_PK)
        return obj


class ExportLog(models.Model):
    """Audit trail for staff-initiated data exports (DSGVO / transparency)."""

    staff_user = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='export_logs',
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    packages = models.JSONField(default=list, blank=True)
    formats = models.JSONField(default=list, blank=True)
    filters = models.JSONField(default=dict, blank=True)
    row_counts = models.JSONField(default=dict, blank=True)
    file_size_bytes = models.PositiveBigIntegerField(default=0)
    filename = models.CharField(max_length=255, blank=True)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Export-Protokoll')
        verbose_name_plural = _('Export-Protokolle')
        ordering = ['-created_at']
        permissions = [
            ('run_data_export', _('Datenexport ausführen')),
        ]

    def __str__(self) -> str:
        user = self.staff_user.get_username() if self.staff_user_id else '—'
        return f'{user} · {self.created_at:%Y-%m-%d %H:%M}'
