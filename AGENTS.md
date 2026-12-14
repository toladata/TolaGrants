# Tola Grants work scope

The active application is modern/. The legacy code outside modern/ is preserved reference, not the deployment target. Read modern/README.md and devdocs/modernization/buildly-standards.md before changing it. Use the modern/.venv interpreter. Work from modern/ for pytest, Ruff and manage.py. Never run legacy migrations against a modern database or vice versa. Avoid reading entire legacy model files: grep first and read bounded slices.

All endpoints must scope through authenticated organization membership. Do not sum different currencies. Use Decimal for money/KPIs. Finalized donor report snapshots are immutable. Test missing-data, decreasing-target, cross-tenant and read-only-role behavior. No email sends, external publication or production DB operations without explicit user authorization.
