# Contributing to TolaGrants

Follow the [setup guide](README.md) and use a disposable development database. Keep changes scoped to the issue and reference its number in the pull request. Include tests for organization boundaries, read-only access and any affected reporting calculations. Use synthetic data in examples.

Run these checks in `modern/` with the virtual environment active.

```sh
python -m pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
ruff check .
ruff format --check .
```

Document changes to import formats and include migrations when models change. Explain how reviewers can verify the result.
