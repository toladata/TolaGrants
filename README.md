# TolaGrants

Manage grants, programs and donor reports in one workspace. A program can draw on multiple grants while retaining its own indicators, reporting deadlines and activity data.

[Project website](https://toladata.github.io/website/) · [Operations and data imports](modern/README.md) · [Report an issue](https://github.com/toladata/TolaGrants/issues)

## Start a local workspace

Use Python 3.12 or later. The Django application lives in `modern/`. SQLite, bundled HTMX and server-rendered pages keep the local setup small.

```sh
cd modern
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:18820
```

Sign in at [the local dashboard](http://127.0.0.1:18820/). Create a workspace, add a donor and record a grant. For sample data, run `python manage.py demo --username YOUR_USERNAME` with an existing account.

## From funding to a report

1. Open Programs, create a program and link grants in the same currency.
2. Define KPIs and record activities by date and location. Import a CSV or connect an administrator-configured partner API. Review the mapping and preview before confirming.
3. Schedule a donor report with a reporting period and due date. Review the figures before finalization, which locks the snapshot. Print or save a PDF for the donor.

Counts represent contacts and can include repeat visits. Keep personal details out of activity imports. Amounts in different currencies stay separate.

## Data and verification

Start with a new database. The [example CSV](modern/examples/grants.csv) shows the grant import format. Run the importer without `--apply` to validate the file first. Historical application code remains available in Git history.

Run `python -m pytest -q` and `python manage.py check` from `modern/` with the virtual environment active. See [Contributing](CONTRIBUTING.md) for additional checks.
