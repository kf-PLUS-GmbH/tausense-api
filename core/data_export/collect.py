import json
from datetime import datetime

from django.db.models import Q
from django.utils import timezone

from alerts.models import AlertEvent
from analytics.models import UsageAnalyticsInstallation
from core.data_export.constants import (
    EXPORT_PACKAGE_ALERT_EVENTS,
    EXPORT_PACKAGE_ANALYTICS,
    EXPORT_PACKAGE_MUNICIPALITIES,
    EXPORT_PACKAGE_READINGS,
    EXPORT_PACKAGE_SENSORS,
    EXPORT_PACKAGE_USER_DATA,
    MAX_EXPORT_READING_ROWS,
)
from core.data_export.options import ExportOptions, PackageSheet
from core.ice_warning import (
    ICE_WARNING_NONE,
    alert_status_for_level,
    precipitation_detected,
    transition_ice_warning_level,
)
from core.utils import calculate_dew_point
from devices.models import (
    AlertPreference,
    PushDigestState,
    PushNotificationState,
    PushToken,
)
from municipalities.models import Municipality
from readings.models import SensorReading
from sensors.models import Sensor


def _iso_dt(value: datetime | None) -> str:
    if value is None:
        return ''
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.utc)
    return value.isoformat()


def _mask_token(token: str) -> str:
    token = (token or '').strip()
    if len(token) <= 16:
        return '***'
    return f'{token[:8]}…{token[-6:]}'


def _sensor_queryset(options: ExportOptions):
    qs = Sensor.objects.select_related('municipality')
    if options.sensor_ids:
        qs = qs.filter(pk__in=options.sensor_ids)
    if options.municipality_id:
        qs = qs.filter(municipality_id=options.municipality_id)
    return qs.order_by('id')


def collect_readings(options: ExportOptions) -> tuple[PackageSheet, dict]:
    """Returns sheet + PDF summary (warning counts, sensor list)."""
    sensors = list(_sensor_queryset(options).filter(active=True))
    sensor_by_id = {s.id: s for s in sensors}
    if options.sensor_ids and not sensors:
        return (
            PackageSheet('readings', ['hinweis'], [['Keine Sensoren für die gewählten IDs.']]),
            {'reading_rows': 0, 'sensors': []},
        )

    sensor_ids = [s.id for s in sensors] if sensors else None
    if sensor_ids is None and options.municipality_id:
        sensor_ids = list(
            Sensor.objects.filter(municipality_id=options.municipality_id).values_list('id', flat=True)
        )

    qs = SensorReading.objects.filter(
        timestamp__gte=options.date_from,
        timestamp__lte=options.date_to,
    ).order_by('sensor_id', 'timestamp')
    if sensor_ids is not None:
        qs = qs.filter(sensor_id__in=sensor_ids)

    headers = [
        'sensor_id',
        'sensor_name',
        'timestamp',
        'air_temperature_c',
        'road_temperature_c',
        'humidity_pct',
        'dew_point_c',
        'ice_warning_level',
        'alert_status',
        'battery_voltage',
    ]
    if options.include_reading_raw_data:
        headers.append('raw_data_json')

    rows: list[list] = []
    status_counts: dict[str, int] = {}
    stored_levels: dict[int, str] = {}
    truncated = False

    for reading in qs.iterator(chunk_size=500):
        if len(rows) >= MAX_EXPORT_READING_ROWS:
            truncated = True
            break

        sensor = sensor_by_id.get(reading.sensor_id)
        if sensor is None:
            sensor = Sensor.objects.filter(pk=reading.sensor_id).first()
            if sensor:
                sensor_by_id[sensor.id] = sensor

        dew_point = calculate_dew_point(reading.air_temperature, reading.humidity)
        prev_level = stored_levels.get(reading.sensor_id, ICE_WARNING_NONE)
        level = transition_ice_warning_level(
            stored_level=prev_level,
            road_temperature=reading.road_temperature,
            air_temperature=reading.air_temperature,
            humidity=reading.humidity,
            dew_point=dew_point,
            precipitation=precipitation_detected(reading.raw_data),
        )
        stored_levels[reading.sensor_id] = level
        status = alert_status_for_level(level)
        status_counts[status] = status_counts.get(status, 0) + 1

        sensor_label = ''
        if sensor:
            sensor_label = sensor.display_name or sensor.name

        row = [
            reading.sensor_id,
            sensor_label,
            _iso_dt(reading.timestamp),
            reading.air_temperature,
            reading.road_temperature,
            reading.humidity,
            round(dew_point, 3),
            level,
            status,
            reading.battery_voltage,
        ]
        if options.include_reading_raw_data:
            row.append(json.dumps(reading.raw_data or {}, ensure_ascii=False))
        rows.append(row)

    summary = {
        'reading_rows': len(rows),
        'truncated': truncated,
        'status_counts': status_counts,
        'sensor_count': len(sensor_ids) if sensor_ids else 'all',
        'from': _iso_dt(options.date_from),
        'to': _iso_dt(options.date_to),
    }
    return PackageSheet('readings', headers, rows), summary


def collect_sensors(options: ExportOptions) -> PackageSheet:
    headers = [
        'id',
        'name',
        'display_name',
        'operator_name',
        'device_name',
        'municipality',
        'latitude',
        'longitude',
        'active',
        'maintenance_mode',
        'ice_warning_level',
        'ice_warning_level_since',
        'sensor_type',
        'location_description',
        'what3words',
        'external_id',
    ]
    rows = []
    for sensor in _sensor_queryset(options):
        rows.append(
            [
                sensor.id,
                sensor.name,
                sensor.display_name,
                sensor.operator_name,
                sensor.device_name,
                sensor.municipality.name if sensor.municipality_id else '',
                sensor.latitude,
                sensor.longitude,
                sensor.active,
                sensor.maintenance_mode,
                sensor.ice_warning_level,
                _iso_dt(sensor.ice_warning_level_since),
                sensor.sensor_type,
                sensor.location_description,
                sensor.what3words,
                sensor.external_id,
            ]
        )
    return PackageSheet('sensors', headers, rows)


def collect_municipalities(_options: ExportOptions) -> PackageSheet:
    headers = ['id', 'name', 'geo_boundary_json']
    rows = []
    for municipality in Municipality.objects.order_by('name'):
        rows.append(
            [
                municipality.id,
                municipality.name,
                json.dumps(municipality.geo_boundary or {}, ensure_ascii=False),
            ]
        )
    return PackageSheet('municipalities', headers, rows)


def collect_user_data(options: ExportOptions) -> list[PackageSheet]:
    user_filter = options.user_id.strip()
    prefs = AlertPreference.objects.all().order_by('user_id')
    if user_filter:
        prefs = prefs.filter(user_id=user_filter)

    pref_rows = []
    for pref in prefs:
        pref_rows.append(
            [
                pref.user_id,
                pref.severity_filter,
                pref.notifications_enabled,
                pref.selected_municipality or '',
                json.dumps(pref.selected_sensor_ids or []),
                json.dumps(pref.notification_schedule or {}),
                _iso_dt(pref.created_at),
                _iso_dt(pref.updated_at),
            ]
        )

    tokens = PushToken.objects.all().order_by('user_id')
    if user_filter:
        tokens = tokens.filter(user_id=user_filter)
    token_rows = []
    for token in tokens:
        token_rows.append(
            [
                token.user_id,
                token.platform,
                _mask_token(token.fcm_token),
                _iso_dt(token.created_at),
                _iso_dt(token.updated_at),
            ]
        )

    states = PushNotificationState.objects.select_related('sensor').order_by('user_id')
    if user_filter:
        states = states.filter(user_id=user_filter)
    state_rows = []
    for state in states:
        sensor = state.sensor
        state_rows.append(
            [
                state.user_id,
                state.sensor_id,
                sensor.display_name or sensor.name if sensor else '',
                state.last_level,
                _iso_dt(state.last_sent_at),
            ]
        )

    digests = PushDigestState.objects.all().order_by('user_id')
    if user_filter:
        digests = digests.filter(user_id=user_filter)
    digest_rows = []
    for digest in digests:
        digest_rows.append(
            [
                digest.user_id,
                digest.last_worst_severity,
                digest.last_sensor_count,
                _iso_dt(digest.last_sent_at),
            ]
        )

    return [
        PackageSheet(
            'user_preferences',
            [
                'user_id',
                'severity_filter',
                'notifications_enabled',
                'selected_municipality',
                'selected_sensor_ids_json',
                'notification_schedule_json',
                'created_at',
                'updated_at',
            ],
            pref_rows,
        ),
        PackageSheet(
            'push_tokens',
            ['user_id', 'platform', 'fcm_token_masked', 'created_at', 'updated_at'],
            token_rows,
        ),
        PackageSheet(
            'push_notification_state',
            ['user_id', 'sensor_id', 'sensor_name', 'last_level', 'last_sent_at'],
            state_rows,
        ),
        PackageSheet(
            'push_digest_state',
            ['user_id', 'last_worst_severity', 'last_sensor_count', 'last_sent_at'],
            digest_rows,
        ),
    ]


def collect_analytics(options: ExportOptions) -> list[PackageSheet]:
    inst_id = options.installation_id.strip()
    qs = UsageAnalyticsInstallation.objects.all().order_by('-last_upload_at')
    if inst_id:
        qs = qs.filter(installation_id=inst_id)

    meta_rows = []
    day_rows = []
    for record in qs:
        meta_rows.append(
            [
                str(record.installation_id),
                record.schema_version,
                _iso_dt(record.client_updated_at),
                _iso_dt(record.first_seen_at),
                _iso_dt(record.last_upload_at),
                record.day_count,
            ]
        )
        days_payload = record.days or {}
        for day_key, payload in sorted(days_payload.items()):
            if not isinstance(payload, dict):
                continue
            day_rows.append(
                [
                    str(record.installation_id),
                    day_key,
                    payload.get('sessions', 0),
                    json.dumps(payload.get('screens') or {}, ensure_ascii=False),
                    json.dumps(payload.get('actions') or {}, ensure_ascii=False),
                ]
            )

    return [
        PackageSheet(
            'analytics_installations',
            [
                'installation_id',
                'schema_version',
                'client_updated_at',
                'first_seen_at',
                'last_upload_at',
                'day_count',
            ],
            meta_rows,
        ),
        PackageSheet(
            'analytics_days',
            ['installation_id', 'day', 'sessions', 'screens_json', 'actions_json'],
            day_rows,
        ),
    ]


def collect_alert_events(options: ExportOptions) -> PackageSheet:
    qs = AlertEvent.objects.select_related('sensor', 'rule').filter(
        triggered_at__gte=options.date_from,
        triggered_at__lte=options.date_to,
    )
    if options.sensor_ids:
        qs = qs.filter(
            Q(sensor_id__in=options.sensor_ids)
            | Q(rule__sensor_id__in=options.sensor_ids),
        )
    if options.municipality_id:
        qs = qs.filter(
            Q(sensor__municipality_id=options.municipality_id)
            | Q(rule__municipality_id=options.municipality_id),
        )

    rows = []
    for event in qs.order_by('-triggered_at')[:50_000]:
        rows.append(
            [
                event.id,
                _iso_dt(event.triggered_at),
                event.rule_id,
                event.rule.name if event.rule_id else '',
                event.sensor_id,
                event.sensor.name if event.sensor_id else '',
                event.triggered_value,
                event.severity,
            ]
        )
    return PackageSheet(
        'alert_events',
        [
            'id',
            'triggered_at',
            'rule_id',
            'rule_name',
            'sensor_id',
            'sensor_name',
            'triggered_value',
            'severity',
        ],
        rows,
    )


def collect_packages(options: ExportOptions) -> tuple[dict[str, PackageSheet | list[PackageSheet]], dict]:
    """Collect all selected export data. Second value: metadata for PDF/log."""
    sheets: dict[str, PackageSheet | list[PackageSheet]] = {}
    meta: dict = {
        'generated_at': _iso_dt(timezone.now()),
        'packages': options.packages,
        'filters': {
            'date_from': _iso_dt(options.date_from),
            'date_to': _iso_dt(options.date_to),
            'sensor_ids': options.sensor_ids,
            'municipality_id': options.municipality_id,
            'user_id': options.user_id or None,
            'installation_id': options.installation_id or None,
        },
    }

    if EXPORT_PACKAGE_READINGS in options.packages:
        sheet, reading_meta = collect_readings(options)
        sheets[EXPORT_PACKAGE_READINGS] = sheet
        meta['readings'] = reading_meta

    if EXPORT_PACKAGE_SENSORS in options.packages:
        sheets[EXPORT_PACKAGE_SENSORS] = collect_sensors(options)

    if EXPORT_PACKAGE_MUNICIPALITIES in options.packages:
        sheets[EXPORT_PACKAGE_MUNICIPALITIES] = collect_municipalities(options)

    if EXPORT_PACKAGE_USER_DATA in options.packages:
        sheets[EXPORT_PACKAGE_USER_DATA] = collect_user_data(options)

    if EXPORT_PACKAGE_ANALYTICS in options.packages:
        sheets[EXPORT_PACKAGE_ANALYTICS] = collect_analytics(options)

    if EXPORT_PACKAGE_ALERT_EVENTS in options.packages:
        sheets[EXPORT_PACKAGE_ALERT_EVENTS] = collect_alert_events(options)

    row_counts: dict[str, int] = {}

    def _count_sheet(sheet: PackageSheet) -> None:
        row_counts[sheet.name] = len(sheet.rows)

    for value in sheets.values():
        if isinstance(value, list):
            for sheet in value:
                _count_sheet(sheet)
        else:
            _count_sheet(value)

    meta['row_counts'] = row_counts
    return sheets, meta