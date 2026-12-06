from datetime import timedelta

EXPORT_PACKAGE_READINGS = 'readings'
EXPORT_PACKAGE_SENSORS = 'sensors'
EXPORT_PACKAGE_MUNICIPALITIES = 'municipalities'
EXPORT_PACKAGE_USER_DATA = 'user_data'
EXPORT_PACKAGE_ANALYTICS = 'analytics'
EXPORT_PACKAGE_ALERT_EVENTS = 'alert_events'

EXPORT_PACKAGES = (
    (EXPORT_PACKAGE_READINGS, 'Messhistorie (inkl. Warnstufen)'),
    (EXPORT_PACKAGE_SENSORS, 'Sensoren (Stammdaten)'),
    (EXPORT_PACKAGE_MUNICIPALITIES, 'Gemeinden (inkl. Grenzen GeoJSON)'),
    (EXPORT_PACKAGE_USER_DATA, 'App-Nutzer (Einstellungen, Push, Zustände)'),
    (EXPORT_PACKAGE_ANALYTICS, 'App-Nutzung (Analytics-Installation)'),
    (EXPORT_PACKAGE_ALERT_EVENTS, 'Alarm-Ereignisse'),
)

EXPORT_FORMAT_CSV = 'csv'
EXPORT_FORMAT_XLSX = 'xlsx'
EXPORT_FORMAT_PDF = 'pdf'

EXPORT_FORMATS = (
    (EXPORT_FORMAT_CSV, 'CSV (Tabellen, ZIP bei mehreren Paketen)'),
    (EXPORT_FORMAT_XLSX, 'Excel (.xlsx, ein Workbook)'),
    (EXPORT_FORMAT_PDF, 'PDF-Bericht (Zusammenfassung + Auszüge)'),
)

MAX_EXPORT_READING_ROWS = 100_000
MAX_EXPORT_HISTORY_DAYS = 365
DEFAULT_EXPORT_HISTORY_DAYS = 7

PDF_TABLE_ROW_LIMIT = 80
READINGS_CHUNK_SIZE = 2_000