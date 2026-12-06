"""Deutsche Anzeigelabels für Exporte (PDF, Excel, CSV)."""

from __future__ import annotations

from core.ice_warning import ICE_WARNING_LABELS

ALERT_STATUS_LABELS = {
    'green': 'Grün – keine Auffälligkeit',
    'yellow': 'Gelb – Glätte möglich',
    'orange': 'Orange – Glätte wahrscheinlich',
    'red': 'Rot – Glätte sehr wahrscheinlich',
}

SEVERITY_FILTER_LABELS = {
    'orange': 'Warnungen ab Orange (Orange und Rot)',
    'red': 'Nur rote Warnungen',
}

PLATFORM_LABELS = {
    'android': 'Android',
    'ios': 'iOS',
}

PACKAGE_LABELS = {
    'user_auskunft': 'App-Nutzer – Datenauskunft',
    'readings': 'Sensor – Messverlauf',
    'sensors': 'Sensoren – Stammdaten',
    'municipalities': 'Gemeinden',
    'analytics': 'App-Nutzung (Analytics)',
    'alert_events': 'Alarm-Ereignisse',
    'user_data': 'App-Nutzer – Datenauskunft',
}


def yes_no(value: bool) -> str:
    return 'Ja' if value else 'Nein'


def ice_level_label(level: str) -> str:
    return ICE_WARNING_LABELS.get(level, level)


def alert_status_label(status: str) -> str:
    return ALERT_STATUS_LABELS.get(status, status)


def severity_filter_label(value: str) -> str:
    return SEVERITY_FILTER_LABELS.get(value, value)


def platform_label(value: str) -> str:
    return PLATFORM_LABELS.get(value, value)


def format_notification_schedule(schedule: dict | None) -> str:
    if not schedule or not isinstance(schedule, dict):
        return 'Keine Einschränkung'
    if not schedule.get('enabled'):
        return 'Rund um die Uhr (keine Ruhezeit)'
    start = schedule.get('start') or '?'
    end = schedule.get('end') or '?'
    tz = schedule.get('timezone') or 'Europe/Berlin'
    weekdays = schedule.get('weekdays')
    days = ''
    if weekdays:
        names = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
        days = ', '.join(names[d - 1] for d in weekdays if 1 <= d <= 7)
        days = f' · Tage: {days}'
    return f'Ruhezeit {start}–{end} ({tz}){days}'


def format_sensor_favorites(sensor_ids: list, name_by_id: dict[int, str]) -> str:
    if not sensor_ids:
        return 'Keine einzelnen Sensoren (nur Gemeinde oder kein Abo)'
    parts = []
    for sid in sensor_ids:
        try:
            pk = int(sid)
        except (TypeError, ValueError):
            continue
        label = name_by_id.get(pk, f'Sensor #{pk}')
        parts.append(f'{label} (#{pk})')
    return '; '.join(parts) if parts else '—'