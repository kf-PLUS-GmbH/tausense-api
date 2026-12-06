import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('core', '0001_app_maintenance_settings'),
    ]

    operations = [
        migrations.CreateModel(
            name='ExportLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('packages', models.JSONField(blank=True, default=list)),
                ('formats', models.JSONField(blank=True, default=list)),
                ('filters', models.JSONField(blank=True, default=dict)),
                ('row_counts', models.JSONField(blank=True, default=dict)),
                ('file_size_bytes', models.PositiveBigIntegerField(default=0)),
                ('filename', models.CharField(blank=True, max_length=255)),
                ('success', models.BooleanField(default=True)),
                ('error_message', models.TextField(blank=True)),
                (
                    'staff_user',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='export_logs',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                'verbose_name': 'Export-Protokoll',
                'verbose_name_plural': 'Export-Protokolle',
                'ordering': ['-created_at'],
                'permissions': [('run_data_export', 'Datenexport ausführen')],
            },
        ),
    ]