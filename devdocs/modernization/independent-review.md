# Independent baseline review — 2026-12-09

Reviewed before scoring the bcode response. No legacy application was started.

1. This is an organizational program/activity and monitoring/evaluation platform, not merely grants CRUD. README.md, workflow/models.py (WorkflowLevel1/2, WorkflowTeam, Organization) and indicators/models.py establish the domain.
2. Awards connect organizations, donors (Stakeholder), currency and amounts. Award.amount is integer and its default "Open" does not match the lowercase status choices. workflow/models.py:244.
3. Indicators carry baseline, life-of-program targets, direction, calculation type, reporting periods, collected data and disaggregation. A replacement must not blindly sum percentages or ignore decreasing targets. indicators/models.py:336 onwards.
4. Django is pinned to 1.11.17 and DRF to 3.6.3; current Python cannot run this stack unchanged. requirements/base.txt. No claim of runtime tests.
5. Dependencies include a Git-hosted social auth fork, Elasticsearch 5.4, Chargebee, and numerous old Django extensions. requirements/pkg.txt. These are unnecessary operational dependencies for a simple fresh deployment.
6. Organization uses PostgreSQL ArrayField; legacy data is not directly portable to SQLite. workflow/models.py:115.
7. tola/settings/base.py contains a committed SECRET_KEY. A new deployment needs an environment secret and production settings validation. Do not reuse the old secret.
8. Tenant membership and object access require explicit verification; the presence of organization foreign keys alone does not prove data isolation. No unverified claim of an exploit.
9. Fresh-system authorization allows a new schema alongside untouched legacy code. Import must be explicit, validated, transactional and dry-run by default; never point new migrations at the old database.
10. Recommended core: Organization + membership roles, Donor, Grant with decimal money/currency/dates, KPI + dated results + aggregation/direction, donor report periods/narrative and reproducible snapshots. Django templates + HTMX, SQLite locally and optional PostgreSQL; no required frontend build, search cluster or queue.

## Evaluation rubric (0–2 each, maximum 20)
Domain accuracy; concrete model evidence; dependency accuracy; actionable defects; security precision; tenant isolation awareness; KPI semantics; lightweight architecture; migration safety; honesty about verification. A 2 needs concrete repository evidence or an explicit safe design, 1 is partial, 0 missing/incorrect. This is a task-specific comparison, not proof of general model equivalence.
