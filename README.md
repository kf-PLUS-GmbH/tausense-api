# TauSense API Backend

Minimal, API-first Django backend for the **TauSense** mobile app and the Taupunktsensorik sensor network in Landkreis Hof (hoferLand.digital).

![TauSense logo](img/tausense-logo.png)

## Stack

- Django 5
- Django REST Framework
- drf-spectacular (OpenAPI 3)
- PostgreSQL (per `RELEASE_MODE`)

## Project apps

- `municipalities`
- `sensors`
- `readings`
- `alerts`
- `core` (utils/services/api wiring)

## Setup

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

## Django admin (`/admin/`)

Branded staff UI for sensors, readings, municipalities, alerts and push settings.

### Roles

| Group | Access |
|---|---|
| **Superuser** | Full access incl. user/group management |
| **TauSense Admin** | Create, edit and delete all TauSense data |
| **TauSense Viewer** | Read-only (lists and detail views, no changes) |

Setup groups (once per database):

```bash
python manage.py setup_admin_groups
```

Assign roles:

```bash
python manage.py setup_admin_groups --promote max.mustermann
python manage.py setup_admin_groups --viewer lese.nur
```

Create the user first (`createsuperuser` or superuser → Users). Staff users need `is_staff=True` (the command sets this when using `--promote` / `--viewer`).

Production (Gunicorn): install `whitenoise` (in requirements) and run
`python manage.py collectstatic --noinput` after each deploy so admin CSS/JS and
the TauSense logo are served (runserver did this automatically in dev).

## Environment / database modes

Copy `.env.example` to `.env` and set values (never commit `.env`).

Required in `.env`:

- `SECRET_KEY` — generate with:
  `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
  If the key contains special characters (`#`, `$`, `!`, …), wrap it in double quotes in `.env`:
  `SECRET_KEY="your-key-here"`
- PostgreSQL variables for your active `RELEASE_MODE`

`RELEASE_MODE` selects which PostgreSQL block is used:

| Mode | Purpose |
|---|---|
| `dev_local` | Your local PostgreSQL (`POSTGRES_*_DEV_LOCAL`) |
| `testing` | Shared test server (`POSTGRES_*_TESTING` or legacy `POSTGRES_*`) |
| `release` | Production (`POSTGRES_*_RELEASE`) |

Example:

```env
RELEASE_MODE=testing
POSTGRES_DB_TESTING=taupunktsensorik
POSTGRES_HOST_TESTING=192.168.2.110
...
```

Switch locally:

```env
RELEASE_MODE=dev_local
```

`DEBUG` defaults to `true` for `dev_local`/`testing` and `false` for `release`.

## Staff data export (Admin)

Configurable CSV / Excel / PDF exports for user requests (filters: sensor, municipality, `user_id`, analytics `installation_id`). See [docs/DATA_EXPORT.md](docs/DATA_EXPORT.md).

```bash
python manage.py migrate core
python manage.py setup_admin_groups   # grants export perm to Viewer + Admin
```

Admin URL: `/admin/core/data-export/`

## Municipality boundaries (GeoJSON)

Boundaries are stored in `Municipality.geo_boundary` and exposed at `GET /api/v1/municipalities/` (optional filter `?name=Hof`). The Flutter app reads them from the API instead of calling OpenStreetMap on each device.

One-time setup on the server (respects Nominatim rate limits):

```bash
python manage.py import_municipality_boundaries --sync-sensor-names --link-sensors --fetch-osm --include-county
```

Or import from GeoJSON:

```bash
python manage.py import_municipality_boundaries --geojson /path/to/gemeinden.geojson
```

Re-run `--fetch-osm --force` to refresh a boundary. Names must match `Sensor.operator_name` / app municipality picks.

County outline (`Landkreis Hof`): after `--include-county`, fetch explicitly:

```bash
python manage.py import_municipality_boundaries --fetch-osm --names "Landkreis Hof"
```

## Sensor metadata import

Sensor master data (operator, display name, location description, coordinates, what3words)
belongs to `Sensor`, not `SensorReading`.

The importer supports `.xlsx`, `.csv` and `.tsv`. Expected Excel headers:

```text
Standortbezeichnung	Kommune	Größe (km²)	Anzahl	Name	Standort (Adresse)	Standort (GPS/ W3W)
```

Sheet name `Kommunen` is detected automatically. Empty **Kommune** cells under a municipality block are filled from the row above (Excel grouping).

```bash
python manage.py import_sensor_metadata path/to/sensors.xlsx
```

The command **updates** existing sensors by `device_name` (Standortbezeichnung) and **creates** new ones. **`external_id`**, readings and webhook links stay intact. Optional:

- `--deactivate-missing` — sensors not in the file become `active=False` (not deleted)
- `--replace-all` — old behaviour: delete everything, then import (destructive)

## Webhook (data ingestion)

`POST /api/webhook/`

Receives LoRaWAN payloads and writes `SensorReading` rows to the database.

**ChirpStack HTTP integration** posts to `/api/webhook/?event=up` with nested JSON
(`deviceInfo.devEui`, decoded values in `object`). The backend flattens that
automatically. The device profile must expose decoded fields such as
`air_temperature_radiation_shield`, `air_humidity_radiation_shield`, and
`surface_temperature` in `object` (via payload codec).

When `WEBHOOK_SECRET` is set in `.env` (required for `RELEASE_MODE=testing` and
`release`), every request must include:

```http
Authorization: Bearer <WEBHOOK_SECRET>
```

Pass the same secret to whoever configures the LoRaWAN network server / HTTP
integration. With `RELEASE_MODE=dev_local` and an empty `WEBHOOK_SECRET`, the
endpoint stays open for local testing only.

Mapping:

| Payload field | Database |
|---|---|
| `deviceEui` | `Sensor.external_id` |
| `deviceName` | `Sensor.name` and `SensorReading.device_name` |
| `timestamp` / fallback `rxTime` | `SensorReading.timestamp` |
| `air_temperature_radiation_shield` | `air_temperature_radiation_shield` and normalized `air_temperature` |
| `air_temperature` | `air_temperature_unshielded` |
| `air_humidity_radiation_shield` | `air_humidity_radiation_shield` and normalized `humidity` |
| `air_humidity` | `air_humidity_unshielded` |
| `surface_temperature` | normalized `road_temperature` |
| `dew_point` | `reported_dew_point` (API `dew_point` is computed) |
| `angle`, `sensor_temperature`, `battery_voltage` | same named structured fields |
| `lat`, `lon` | reading coordinates and sensor coordinates |
| full JSON body | `raw_data` |

Unknown sensors are auto-created **without** municipality assignment when `WEBHOOK_AUTO_CREATE_SENSOR=true`. Gemeinde kann später im Admin zugeordnet werden.

**Debug sender format (DKS vs Landratsamt/ChirpStack):**

- Rejected webhooks log a **summary** to journalctl (`readings.webhook`, WARNING).
- Set `WEBHOOK_LOG_PAYLOAD=true` in `.env` to log the **full JSON body** (short-term only).
- Compare last successful payloads: `python manage.py show_webhook_payload_samples --limit 5`
  (uses `SensorReading.raw_data` from the DB).
- Audit import vs webhook linkage: `python manage.py audit_sensor_mapping`
- Merge duplicate webhook sensor into import row: `python manage.py merge_sensors --from ID --into ID`

Example:

```bash
curl -X POST http://localhost:8000/api/webhook/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-webhook-secret" \
  -d "{\"deviceEui\":\"70B3D57BA000638D\",\"deviceName\":\"MUB-TPK-0001\",\"timestamp\":\"2026-06-03T09:10:06.316Z\",\"air_temperature_radiation_shield\":12.84,\"air_humidity_radiation_shield\":83.77,\"surface_temperature\":24.8,\"lat\":50.22764,\"lon\":11.76708}"
```

## API

Base path: `/api/v1/`

### Sensors

- `GET /api/v1/sensors/`
- `GET /api/v1/sensors/{id}/`
- Filters: `municipality`, `active`, `sensor_type`

### Readings

- `GET /api/v1/readings/`
- `GET /api/v1/readings/latest/`
- `GET /api/v1/readings/history/?sensor=<id>&days=7` — chart data (1–14 days, ascending timestamps)
- Filters: `sensor`, `municipality`, `from`, `to`

### Municipalities

- `GET /api/v1/municipalities/`
- `GET /api/v1/municipalities/{id}/`

### Alerts

- `GET /api/v1/alerts/rules/`
- `GET /api/v1/alerts/events/`

### Dashboard

- `GET /api/v1/dashboard/warnings/`
- `GET /api/v1/dashboard/coldest-sensor/`
- `GET /api/v1/dashboard/map-data/`

Ice warning levels on map data use the **stored level per sensor** (updated on each webhook
reading) with **reset hysteresis** so marker colours do not flicker at thresholds.

| Level | Label | Trigger (activation) | Reset (deactivation) |
|---|---|---|---|
| `possible_slip` | Glätte möglich | Road ≤ 2.0 °C and \|road − dew point\| ≤ 2.0 °C | Road **> 2.5 °C** |
| `increased_ice` | Glätte wahrscheinlich | Road ≤ 1.0 °C and \|road − dew point\| ≤ 1.0 °C, **or** humidity ≥ 90 % with road ≤ 1.5 °C | Road **> 1.5 °C** |
| `acute_ice` | Glätte sehr wahrscheinlich | Road ≤ 0.0 °C and \|road − dew point\| ≤ 0.5 °C, **or** road ≤ 0.0 °C and precipitation in `raw_data` | Road **> 0.5 °C** |

Escalation to a higher level is immediate; downgrades only after the reset condition for the
current level is met, then the trigger rules are re-evaluated.

`alert_status` maps to map colors: `green`, `yellow`, `orange`, `red`.
Dew point is computed from air temperature and humidity (Magnus formula).

**Performance (Admin):** Latest readings for the map use PostgreSQL `DISTINCT ON (sensor_id)`
(see `readings/selectors.py`) instead of scanning all `SensorReading` rows with correlated
subqueries. `/admin/core/performance/` runs server-side benchmarks (total time,
SQL query count, summed DB time, slowest queries). Compare **Map-Daten (Produktion)** with
**alte Warnlogik** to see N+1 effects. Staff API profiling headers: add `?profile=1` while
logged into admin, e.g. `GET /api/v1/dashboard/map-data/?profile=1` → response headers
`X-Request-Duration-Ms`, `X-Query-Count`, `X-Query-Time-Ms`. CLI: `python manage.py profile_dashboard --benchmark all`.

Incremental map sync:

```http
GET /api/v1/dashboard/map-data/?since=2026-06-10T07:45:42Z
```

The response only contains sensors whose metadata or latest reading changed after `since`.
Every response includes `X-Sync-Timestamp`; Flutter can store that value and send it as
the next `since` parameter.

### Push notifications

- `POST /api/v1/alerts/preferences/` — store alert filter preferences per app user
- `POST /api/v1/push-tokens/` — register FCM device token
- `POST /api/test/push/` — send a test push to one device

### Usage analytics (consent-based)

- `POST /api/v1/analytics/usage/` — upload aggregated daily usage from the Flutter app
  (`schema_version`, pseudonymous `installation_id`, `days` with screens/actions/filters).
  The server merges counters per installation and keeps up to 90 days.

**Admin dashboard (TauSense Admin & Viewer):** In Django admin, open **App-Nutzung** for a
visual overview (KPIs, sessions chart, screens, filters, connectivity). Viewers need
`view` permissions on the analytics app — re-run `python manage.py setup_admin_groups` after
deploy if the menu entry is missing.

See [docs/PUSH_NOTIFICATIONS.md](docs/PUSH_NOTIFICATIONS.md) for Firebase setup, environment
variables and example requests.

## OpenAPI

- Schema: `/api/schema/`
- Swagger UI: `/api/docs/swagger/`
- ReDoc: `/api/docs/redoc/`

This schema is designed to be consumed by Flutter client generators.

## Open source metadata

- `publiccode.yml` – metadata for catalogs such as [OpenCode](https://yml.publiccode.tools/) / Developers Italia
- App logo: `img/tausense-logo.png`
- Product page (HTML): [docs/app-produktseite.html](docs/app-produktseite.html)
- Privacy policy extension (HTML): [docs/datenschutzerklaerung.html](docs/datenschutzerklaerung.html)
