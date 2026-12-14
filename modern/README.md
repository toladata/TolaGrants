# Tola Grants

A fresh, lightweight grants and impact workspace: Django 5.2 LTS, Python 3.12+, server-rendered HTML and locally bundled HTMX. SQLite works out of the box; PostgreSQL is optional. No Node build, search cluster, billing service or background queue is required.

## Start locally

```sh
cd modern
uv venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver 127.0.0.1:18820
```

Open http://127.0.0.1:18820, sign in, create a workspace, add a donor, then add a grant. Inside a grant, define KPIs, record results/evidence and spending, and plan donor reports. Workspace owners can create team accounts; users can change their own passwords. Roles: owner (team + data), editor (data), viewer (read/export).

Optional demo: `python manage.py demo --username YOUR_USERNAME`. It creates a separate organization and never resets passwords. The local evaluation account is `demo-admin`; its generated password is stored outside Git in `/tmp/tola-grants-login.json` on the development Mac.

## Reports and calculations

Amounts use Decimal and remain separate by currency; this is grant budget tracking, not bank reconciliation. KPI sum/latest/average aggregation is explicit. Average is an unweighted arithmetic mean, so do not use it for population-weighted percentages without preprocessing. Progress compares actual against baseline and target, supports decreasing targets and overachievement, and shows no data distinctly from zero.

Reports use observations and expenses within the selected period; remaining budget includes spending through period end. Current KPI target/baseline apply to draft reports. Finalization preserves figures, donor/grant labels and narrative in an immutable snapshot. Later corrections require a new report. CSV export escapes formula-like cells. Browser Print → Save as PDF gives a clean donor copy. No email is sent automatically.

## Import legacy grants

See `../devdocs/modernization/import-mapping.md`. The implemented bridge accepts a mapped CSV of grants and donors, validates all rows, and defaults to dry run:

```sh
python manage.py import_grants examples/grants.csv --organization 1
python manage.py import_grants examples/grants.csv --organization 1 --apply
```

Never connect the modern migrations to the legacy database. Raw legacy Django dumps, historical KPI observations, attachments and multi-donor award splits require explicit mapping; the importer does not silently reinterpret them.

## Verification

```sh
python -m pytest --cov=grants --cov-fail-under=70
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
```

`tests/browser.cjs` exercises the full browser flow, HTMX filtering, no-JS fallback and mobile layout. Set `PLAYWRIGHT_MODULE`, `CHROME_PATH`, `TOLA_URL` and `TOLA_LOGIN_FILE` as needed. It creates a dedicated acceptance workspace on the development database.

## Deploy

Use a fresh database and back it up regularly. Set `DJANGO_DEBUG=0`, a new random `DJANGO_SECRET_KEY` of at least 50 characters, `DJANGO_ALLOWED_HOSTS`, and optional `DJANGO_TIME_ZONE`. Never reuse the legacy secret. Serve behind HTTPS and configure rate limiting on login at the reverse proxy. Do not enable forwarded-proto trust unless your trusted proxy strips client-supplied headers.

Runtime packages are pinned in `requirements.lock`. Run `python manage.py migrate`, `python manage.py collectstatic --noinput`, then `gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 2`. SQLite is suitable for a small single-instance deployment. For concurrent teams install `.[postgres]` and set POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST and POSTGRES_PORT. PostgreSQL integration is not yet exercised by the local SQLite test suite.

Docker build context is **modern/**, so legacy dependencies are excluded: `docker build -t tola-grants modern`. Mount a writable `/data` volume for SQLite and pass the production environment. Run migrations and collectstatic before starting the service. Production TLS, backups, mail delivery, password-reset email configuration and public hosting are deployment responsibilities; this task did not deploy a public instance.

HTMX 2.0.11 is vendored under its BSD 2-Clause license. The core application has only Django, WhiteNoise and Gunicorn as direct runtime dependencies.

## Programs

Open Programs → New program. Set the budget and dates, then link funding grants
in the same currency and workspace. Add program KPIs with a baseline, target
and aggregation. Record activities manually or import partner CSV data from
the target program. Use a consistent source name and unique event references.
Map date, location, beneficiary count and event reference, optionally mapping
both KPI name and value. Dates use YYYY-MM-DD. Preview and confirm within
15 minutes. Each upload supports 500 rows and 100 KB. Invalid or repeated
rows stop the entire batch. Only upload aggregate data without personal details.

Reach counts contacts. Repeat visits count again. For multiple indicators
from one activity, use different references and record reach only once.
Filter by location to see local results against the program-wide targets.
Schedule reports for funding donors with a period and due date. Reports cover
all program locations. Finalize to lock the figures, then print or save as PDF.
Sending to donors is manual. The legacy source outside modern/ remains for
migration reference and is excluded from this application.

## Program API reporting

Configure TOLA_PROGRAM_FEEDS in the server environment as JSON. Each organization ID maps feed names to an HTTPS endpoint without query parameters, the name of a server-side bearer token environment variable and a list of local program IDs. Use stable short feed names (at most 95 characters). Example for organization 7 and program 42:

```json
{"7":{"Survey":{"programs":[42],"url":"https://partner.example.org/results","token_env":"SURVEY_TOKEN"}}}
```

Restart the app after changing configuration. Set SURVEY_TOKEN separately in the deployment secret store. Never put credentials in the URL or commit them. The server requests GET /results?program_id=42 with a bearer token. Use a trusted partner endpoint returning application/json, at most 100 KB and 500 flat, uniformly shaped rows. Every row must have the requested numeric program_id. Only send aggregated non-personal activity data.

```json
{"results":[{"program_id":42,"date":"2026-04-01","location":"East","beneficiaries":24,"reference":"event-27","kpi":"Delay","value":6}]}
```

An editor opens a program, selects **Import CSV or API**, fetches a feed, maps the columns and confirms a preview within 15 minutes. KPI names must already exist for that program. Reusing an event reference within the same source and program rejects the batch. This is a manual import, with no scheduled sync or automatic overwrites. Reports show whole-program results, including each source and the funding grants. Finalizing freezes this data. Older frozen reports keep their original contents.
