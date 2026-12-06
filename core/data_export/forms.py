from datetime import timedelta

from django import forms
from django.utils import timezone

from core.data_export.constants import (
    DEFAULT_EXPORT_HISTORY_DAYS,
    EXPORT_FORMAT_PDF,
    EXPORT_FORMAT_XLSX,
    EXPORT_FORMATS,
    EXPORT_PACKAGES,
    MAX_EXPORT_HISTORY_DAYS,
)
from municipalities.models import Municipality

# Browser <input type="datetime-local"> (ohne Sekunden/Zeitzone)
_DATETIME_LOCAL_INPUT_FORMATS = [
    '%Y-%m-%dT%H:%M',
    '%Y-%m-%dT%H:%M:%S',
]


class StaffDataExportForm(forms.Form):
    packages = forms.MultipleChoiceField(
        choices=EXPORT_PACKAGES,
        widget=forms.CheckboxSelectMultiple,
        initial=[
            EXPORT_PACKAGES[0][0],  # readings
            EXPORT_PACKAGES[1][0],  # sensors
            EXPORT_PACKAGES[3][0],  # user_data
        ],
        label='Datenpakete',
    )
    formats = forms.MultipleChoiceField(
        choices=EXPORT_FORMATS,
        widget=forms.CheckboxSelectMultiple,
        initial=[EXPORT_FORMAT_XLSX, EXPORT_FORMAT_PDF],
        label='Formate',
    )
    date_from = forms.DateTimeField(
        required=False,
        label='Von (Messhistorie / Alarme)',
        input_formats=_DATETIME_LOCAL_INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
        help_text='Leer = Standard (7 Tage vor „Bis“).',
    )
    date_to = forms.DateTimeField(
        required=False,
        label='Bis',
        input_formats=_DATETIME_LOCAL_INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
    )
    sensor_ids = forms.CharField(
        required=False,
        label='Sensor-IDs',
        help_text='Kommagetrennt, z. B. 923, 60 (optional).',
    )
    municipality = forms.ModelChoiceField(
        queryset=Municipality.objects.order_by('name'),
        required=False,
        empty_label='— alle Gemeinden —',
        label='Gemeinde-Filter',
    )
    user_id = forms.CharField(
        required=False,
        label='App user_id',
        help_text='Optional; filtert Push-Einstellungen und Tokens.',
    )
    installation_id = forms.CharField(
        required=False,
        label='Analytics installation_id (UUID)',
    )
    include_reading_raw_data = forms.BooleanField(
        required=False,
        initial=False,
        label='Rohdaten (raw_data) in Messhistorie',
    )

    def clean_packages(self):
        value = self.cleaned_data.get('packages') or []
        if not value:
            raise forms.ValidationError('Mindestens ein Datenpaket wählen.')
        return value

    def clean_formats(self):
        value = self.cleaned_data.get('formats') or []
        if not value:
            raise forms.ValidationError('Mindestens ein Exportformat wählen.')
        return value

    def clean_sensor_ids(self):
        raw = (self.cleaned_data.get('sensor_ids') or '').strip()
        if not raw:
            return []
        ids: list[int] = []
        for part in raw.split(','):
            part = part.strip()
            if not part:
                continue
            try:
                ids.append(int(part))
            except ValueError as exc:
                raise forms.ValidationError(f'Ungültige Sensor-ID: {part}') from exc
        return ids

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned

        end = cleaned.get('date_to') or timezone.now()
        if timezone.is_naive(end):
            end = timezone.make_aware(end, timezone.get_current_timezone())
        start = cleaned.get('date_from')
        if start is None:
            start = end - timedelta(days=DEFAULT_EXPORT_HISTORY_DAYS)
        elif timezone.is_naive(start):
            start = timezone.make_aware(start, timezone.get_current_timezone())

        if end <= start:
            self.add_error('date_to', '„Bis“ muss nach „Von“ liegen.')

        span_days = (end - start).total_seconds() / 86400
        if span_days > MAX_EXPORT_HISTORY_DAYS:
            self.add_error(
                'date_to',
                f'Zeitraum max. {MAX_EXPORT_HISTORY_DAYS} Tage.',
            )

        cleaned['resolved_date_from'] = start
        cleaned['resolved_date_to'] = end
        return cleaned

    def to_export_options(self):
        municipality = self.cleaned_data.get('municipality')
        from core.data_export.options import ExportOptions

        return ExportOptions(
            packages=list(self.cleaned_data['packages']),
            formats=list(self.cleaned_data['formats']),
            date_from=self.cleaned_data['resolved_date_from'],
            date_to=self.cleaned_data['resolved_date_to'],
            sensor_ids=self.cleaned_data['sensor_ids'],
            municipality_id=municipality.pk if municipality else None,
            user_id=(self.cleaned_data.get('user_id') or '').strip(),
            installation_id=(self.cleaned_data.get('installation_id') or '').strip(),
            include_reading_raw_data=bool(self.cleaned_data.get('include_reading_raw_data')),
        )