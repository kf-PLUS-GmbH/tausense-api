from datetime import timedelta

from django import forms
from django.utils import timezone

from core.data_export.constants import (
    DEFAULT_EXPORT_HISTORY_DAYS,
    EXPORT_FORMAT_PDF,
    EXPORT_FORMAT_XLSX,
    EXPORT_FORMATS,
    EXPORT_PACKAGE_USER_AUSKUNFT,
    EXPORT_PACKAGES,
    EXPORT_PACKAGES_ADVANCED,
    MAX_EXPORT_HISTORY_DAYS,
)
from municipalities.models import Municipality

_DATETIME_LOCAL_INPUT_FORMATS = [
    '%Y-%m-%dT%H:%M',
    '%Y-%m-%dT%H:%M:%S',
]


class StaffDataExportForm(forms.Form):
    packages = forms.MultipleChoiceField(
        choices=EXPORT_PACKAGES,
        widget=forms.CheckboxSelectMultiple,
        initial=[EXPORT_PACKAGE_USER_AUSKUNFT],
        label='Hauptexport',
    )
    packages_advanced = forms.MultipleChoiceField(
        choices=EXPORT_PACKAGES_ADVANCED,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label='Erweitert (intern / Technik)',
    )
    formats = forms.MultipleChoiceField(
        choices=EXPORT_FORMATS,
        widget=forms.CheckboxSelectMultiple,
        initial=[EXPORT_FORMAT_XLSX, EXPORT_FORMAT_PDF],
        label='Formate',
    )
    date_from = forms.DateTimeField(
        required=False,
        label='Von',
        input_formats=_DATETIME_LOCAL_INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
        help_text='Nur für Sensor-Messverlauf / Alarme. Leer = 7 Tage vor „Bis“.',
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
        label='Sensor-Nummern',
        help_text='Optional, kommagetrennt (z. B. 923, 60).',
    )
    municipality = forms.ModelChoiceField(
        queryset=Municipality.objects.order_by('name'),
        required=False,
        empty_label='— alle Gemeinden —',
        label='Gemeinde',
    )
    user_id = forms.CharField(
        required=False,
        label='Nutzer-ID aus der App',
        help_text='Pflicht bei Datenauskunft. Steht in der App bzw. in den Push-Einstellungen im Admin.',
    )
    installation_id = forms.CharField(
        required=False,
        label='Analytics-Installations-ID (UUID)',
        help_text='Nur für erweiterten Export „App-Nutzung“.',
    )
    include_reading_raw_data = forms.BooleanField(
        required=False,
        initial=False,
        label='Technische Rohdaten in Messverlauf (JSON)',
    )

    def clean_packages(self):
        return list(self.cleaned_data.get('packages') or [])

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned

        main = list(cleaned.get('packages') or [])
        advanced = list(cleaned.get('packages_advanced') or [])
        if not main and not advanced:
            self.add_error(
                'packages',
                'Mindestens einen Export aus „Hauptexport“ oder „Erweitert“ wählen.',
            )
            return cleaned

        merged = main + advanced
        cleaned['merged_packages'] = merged

        if EXPORT_PACKAGE_USER_AUSKUNFT in merged and not (cleaned.get('user_id') or '').strip():
            self.add_error(
                'user_id',
                'Bei Datenauskunft bitte die Nutzer-ID angeben.',
            )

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
                raise forms.ValidationError(f'Ungültige Sensor-Nummer: {part}') from exc
        return ids

    def to_export_options(self):
        municipality = self.cleaned_data.get('municipality')
        from core.data_export.options import ExportOptions

        return ExportOptions(
            packages=list(self.cleaned_data['merged_packages']),
            formats=list(self.cleaned_data['formats']),
            date_from=self.cleaned_data['resolved_date_from'],
            date_to=self.cleaned_data['resolved_date_to'],
            sensor_ids=self.cleaned_data['sensor_ids'],
            municipality_id=municipality.pk if municipality else None,
            user_id=(self.cleaned_data.get('user_id') or '').strip(),
            installation_id=(self.cleaned_data.get('installation_id') or '').strip(),
            include_reading_raw_data=bool(self.cleaned_data.get('include_reading_raw_data')),
        )