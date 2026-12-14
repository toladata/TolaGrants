# Verification — 2026-12-09

- Fresh application: 40 pytest tests passed; 86.78% (87% rounded) coverage of grants. KPI module has 100% line coverage and 15 acceptance cases including the supervisor-added precision regression.
- Ruff check and format check passed after cleanup.
- Django check: no issues. makemigrations --check --dry-run: no pending migrations.
- Django check --deploy --fail-level WARNING: no issues with production secret/host/debug settings supplied.
- Chrome browser acceptance: login, organization onboarding, donor creation, grant creation, KPI setup/result/evidence, expense, donor report creation/finalization, CSV export, HTMX search, no-JavaScript fallback, and 390px mobile layout all passed. Screenshots are in screenshots/.
- bcode: 150 tests passed, four opt-in integrations skipped. Real Alderaan reviews and KPI code changes were exercised separately, recorded in agent-evaluation.md.
- bcode 0.5.2 installer: SHA-256 matched, extracted app signature verified, relocated frozen backend/Git/runtime/authenticated UI smoke test passed and backend exited cleanly with its owner.
- Buildly MCP DoD: 4 passed, 0 failed, 5 review items. Its recommendation is not an independent release approval. PR/Labs issue/release linkage remain review items; this session did not publish a PR or update Labs because no authenticated product context was available.

Limitations: local SQLite and Chrome tested; PostgreSQL, container build, production TLS/reverse proxy, mail delivery and production load have not been exercised. No production data was touched. Legacy import is a validated grants/donors CSV bridge, not a full historical database migration. Corrections preserve finalized report snapshots but are not a comprehensive field-level audit log.
