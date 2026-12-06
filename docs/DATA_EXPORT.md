# Datenexport (Admin)

Staff-Nutzer mit Berechtigung **„Datenexport ausführen“** (`core.run_data_export`) können unter:

**Admin → Startseite → Datenexport**  
oder direkt: `/admin/core/data-export/`

gezielte Exporte für Nutzeranfragen (DSGVO), Auswertung und Dokumentation erzeugen.

**TauSense Viewer** erhalten die Berechtigung über:

```bash
python manage.py setup_admin_groups
```

(bereits bestehende Viewer-Gruppe wird aktualisiert).

## Datenpakete

| Paket | Inhalt |
|--------|--------|
| Messhistorie | Messwerte + berechnete Warnstufe (`ice_warning_level`, `alert_status`) mit Hysterese |
| Sensoren | Stammdaten |
| Gemeinden | Name + GeoJSON-Grenze |
| App-Nutzer | Einstellungen, maskierte FCM-Tokens, Push-Zustände |
| App-Nutzung | Analytics nach `installation_id` (optional UUID-Filter) |
| Alarm-Ereignisse | `AlertEvent` im gewählten Zeitraum |

## Formate

- **CSV** – Semikolon, bei mehreren Tabellen als ZIP
- **Excel** – ein Workbook, ein Blatt pro Tabelle
- **PDF** – Bericht mit KPIs, Warnstufen-Balken (Anteil im Zeitraum), Tabellenauszüge

Mehrere Formate gleichzeitig → **ZIP** (`tausense-export.zip`), nur PDF → `tausense-bericht.pdf`.

## Filter

- Zeitraum (max. **365** Tage) für Historie und Alarme
- Sensor-IDs (kommagetrennt)
- Gemeinde
- `user_id` (App-UUID) für Nutzerpakete
- `installation_id` für Analytics

Messhistorie: höchstens **100.000** Zeilen pro Lauf (Schutz vor Überlastung).

## Protokoll

Jeder Export erzeugt einen Eintrag **Export-Protokolle** (`ExportLog`): Benutzer, Pakete, Filter, Zeilenzähler, Dateigröße.

## PDF auf dem Server

Primär **WeasyPrint** (HTML/CSS). Fehlen System-Bibliotheken, fällt das Backend auf **ReportLab** zurück (einfacheres Layout).

Linux (Debian/Ubuntu), falls WeasyPrint meckert:

```bash
apt install libcairo2 libpango-1.0-0 libgdk-pixbuf-2.0-0 libffi-dev shared-mime-info
pip install -r requirements.txt
```

## Migration

```bash
pip install -r requirements.txt   # reportlab, weasyprint (PDF)
python manage.py migrate core
python manage.py setup_admin_groups
sudo systemctl restart gunicorn    # oder euer Dienstname

**Download:** Der Browser speichert die Datei lokal (meist Ordner „Downloads“). Es gibt keinen zweiten Schritt auf der Seite.
Nach dem Klick kann es bei vielen Daten **bis ~2 Minuten** dauern (Gunicorn-`--timeout` mindestens **120** in `deploy/tausense.gunicorn.service.example`).
Neuer Eintrag unter **Export-Protokolle** = Export auf dem Server durchgelaufen.

`collectstatic` nicht vergessen (`data_export.css`), sonst nur kosmetisch 404:

```bash
./venv/bin/python manage.py collectstatic --noinput
```
```

Wenn `/admin/` mit **HTTP 500** antwortet direkt nach Deploy: fast immer **Migration fehlt** (`core_exportlog`) oder **Gunicorn ohne Neustart / ohne `pip install`**. Exakter Fehler steht im Dienst-Log (Traceback), z. B. `journalctl -u gunicorn -n 80 --no-pager`.