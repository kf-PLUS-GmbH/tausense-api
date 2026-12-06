from django.contrib.auth.models import Group, User
from django.test import TestCase

from core.data_export.collect import collect_sensors, collect_user_data
from core.data_export.forms import StaffDataExportForm
from core.data_export.options import ExportOptions
from core.data_export.writers import write_xlsx_workbook
from core.roles import GROUP_VIEWER, ensure_admin_groups, user_can_run_data_export
from devices.models import AlertPreference
from municipalities.models import Municipality
from sensors.models import Sensor


class DataExportFormTests(TestCase):
    def test_form_requires_package_and_format(self):
        form = StaffDataExportForm(data={'packages': [], 'formats': []})
        self.assertFalse(form.is_valid())


class DataExportCollectTests(TestCase):
    def setUp(self):
        self.municipality = Municipality.objects.create(
            name='Hof',
            geo_boundary={'type': 'Polygon', 'coordinates': []},
        )
        self.sensor = Sensor.objects.create(
            name='S1',
            municipality=self.municipality,
            sensor_type=Sensor.TYPE_STANDARD,
            active=True,
        )
        AlertPreference.objects.create(
            user_id='test-user-uuid',
            severity_filter='orange',
            notifications_enabled=True,
        )

    def test_collect_sensors_and_user_data(self):
        from django.utils import timezone

        options = ExportOptions(
            packages=['sensors', 'user_data'],
            formats=['xlsx'],
            date_from=timezone.now(),
            date_to=timezone.now(),
            user_id='test-user-uuid',
        )
        sheet = collect_sensors(options)
        self.assertEqual(len(sheet.rows), 1)
        user_sheets = collect_user_data(options)
        self.assertTrue(any(s.name == 'user_preferences' for s in user_sheets))

    def test_write_xlsx(self):
        from django.utils import timezone

        options = ExportOptions(
            packages=['sensors'],
            formats=['xlsx'],
            date_from=timezone.now(),
            date_to=timezone.now(),
        )
        data = write_xlsx_workbook({'sensors': collect_sensors(options)})
        self.assertTrue(data.startswith(b'PK'))


class DataExportPermissionTests(TestCase):
    def test_viewer_can_run_export_after_setup(self):
        ensure_admin_groups()
        user = User.objects.create_user(username='v', password='x', is_staff=True)
        user.groups.add(Group.objects.get(name=GROUP_VIEWER))
        self.assertTrue(user_can_run_data_export(user))