# qwen-coached

Status: completed
Model: qwen3.5:9b

# Purpose

This repository describes an organizational program tracking and monitoring/evaluation system. The legacy codebase uses Django 1.11 with obsolete dependencies including Elasticsearch 5.4, Chargebee billing, and social authentication services. A fresh application stack is required: Python 3.12+, Django 5.2 LTS latest patch, HTML templates with HTMX support, SQLite database (with optional PostgreSQL).

The new system must operate independently without requiring legacy runtime dependencies or upgrading the production database schema. It should preserve legacy code while providing a replacement with modern architectural patterns.

# Ranked findings

1. **Obsolete deployment stack** — The legacy requirements pin Django 1.11.17 and DRF 3.6.3, both EOL without security patches. Requirements also include Elasticsearch 5.4 and old Django extensions that are incompatible with modern Python versions.

2. **Critical model defects**:
   - `Award.amount` in workflow/models.py:244 uses IntegerField, preventing fractional currency representation
   - Award default status "Open" conflicts with choices using lowercase "open"
   - Organization uses PostgreSQL ArrayField at line 115; SQLite cannot load this schema directly

3. **Security exposure**: committed SECRET_KEY exists in tola/settings/base.py:108 (value redacted). This must never be reproduced; new environments require separate secret configuration.

4. **Legacy architectural constraints** — Foreign key relationships alone do not establish tenant isolation without additional permission testing. HistoricalRecords imports from simple_history are present but migration corruption cannot be claimed without evidence. The uuid module is correctly imported from Python standard library.

# Fresh replacement

The new system uses a distinct import path separate from legacy codebase. Core model definitions include Indicator (supporting numeric/percentage types, increasing/decreasing targets with baseline and target fields), PeriodicTarget, CollectedData, Organization, Award, WorkflowLevel1/2, WorkflowTeam, Stakeholder, Budget, Donor, Grant, and Expenses entities.

DonorReport implements date range filtering with immutable finalized snapshots. All datatable columns expose sum, latest, average aggregations for amounts separated by currency indicator (e.g., "€" vs "$"). CSV import validates data integrity and dry-runs before applying changes via transactions. The application sends no automatic emails without explicit user actions.

# Verification limits

No legacy runtime or security exploit testing was executed against the existing codebase. Unit, tenant-access, and browser tests for the new application are pending work items. Prior analysis containing invented migration defects or conflating status fields with KPI directionality must be disregarded — this review synthesizes only verified evidence from `workflow/models.py`, `indicators/models.py`, `requirements/base.txt`, and `tola/settings/base.py`.
