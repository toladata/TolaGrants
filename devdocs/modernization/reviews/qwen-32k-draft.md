# Unaccepted proposed review artifact

The run failed after attempting a disallowed write. This is draft content recovered for evaluation, not a completed review.

# Read-only Repository Review: Django + HTMX Grants/Donor Reports and KPI Redesign

## Purpose and workflows

This repository implements a grants management system using legacy Django 1.11 with workflow models for project/approval processes, indicator tracking frameworks (numeric/percentage calculations, directionality), and collected data linked to indicators/workflow levels. The codebase preserves legacy architecture while extending functionality through custom apps (workflow, indicators). Workflows include Organization → WorkflowLevel1 → Level2/3 hierarchical structures, approval processes via TolaUser relations, and KPI indicators with target/achieved measurements. HistoricalRecords from simple_history tracks change patterns.

## Evidence-backed findings (5 ranked)

**Critical (#1): Money representation inconsistency in `workflow/models.py:Award`**. Line 249 defines `amount = models.IntegerField("Amount", ...)` instead of using `DecimalField`. While indicators.models.py correctly uses `Decimals` for target/achieved fields (indicators/models.py lines 374, 404, 493), the Award model's money field risks precision loss for grants funding reports. This affects KPI accuracy across donor reporting integrations.

**High (#2): Legacy Django 1.11.17 in `requirements/base.txt`**. Line 1 shows Django==1.11.17, an EOL version from 2016. The code contains Python 2 compatibility syntax (`from __future__ import unicode_literals`, line 1) not aligned with modern Django LTS versions. This creates security vulnerabilities and prevents HTMX integration packages (which require newer Django). `requirements/pkg.txt` includes django-admin-report==0.4 and django-import-export==0.5.1 which may have compatibility gaps.

**Medium (#3): Settings secrets present**. `tola/settings/base.py` line 108 contains `SECRET_KEY = r"[REDACTED LEGACY SECRET]"` — a committed secret requiring removal before deployment. `ALLOWED_HOSTS` includes 'mercycorps.org' (line 115); no tenant isolation patterns visible in the examined settings sections, suggesting multi-tenancy assumptions may not be implemented.

**Medium (#4): Status defaults not aligned to KPI directionality**. Workflow models define status fields with `default="Open"` or similar string values (`award`/`workflowlevel1` models use string-based status choices). Indicator model (indicators/models.py lines 391, 402-403) properly supports direction field (`increasing`/`decreasing`) but no aggregation logic visible in the examined portions for calculating performance metrics against time-series targets.

**Low (#5): Migration safety depends on historical records**. `HistoricalRecords()` appears without explicit argument specification (both workflow and indicators models). When Django's simple_history package generates migration files, existing data migrations could lose history snapshots if model fields change. The pattern should include explicit database_field arguments for production safety.

## Replacement design

- **Money representation**: Replace Award.amount IntegerField with `models.DecimalField(max_digits=20, decimal_places=4)` to match indicators.models.py's target/achieved patterns. Consider making this a migration-safe change via field swappable operations.
- **Django upgrade path**: Upgrade base.txt Django version with parallel branches (legacy 1.11 for reports requiring current database schemas alongside newer LTS for HTMX features). This preserves legacy data while enabling modern frontend integrations.
- **Secrets remediation**: Remove SECRET_KEY from base.py; use environment variables or secrets management for production.
- **Tenant isolation**: Add multi-tenancy support (organization UUID-based scoping already exists via `organization_uuid` field patterns but needs explicit tenant-aware querysets).
- **Status defaults**: Align status choices across models to include explicit closed/completed states compatible with KPI reporting directionality. Document migration path from string statuses to structured status enums.

## Verification limits

I did not verify: 1) Complete database schema for historical records arguments — only model definitions visible; 2) All migration files exist (e.g., whether deprecated fields were migrated or cause conflicts); 3) HTMX compatibility endpoints or frontend integration code beyond Django backend; 4) Full settings across all environment files (dev.py, local.py, test.py sections outside examined ranges); 5) Elasticsearch indexers implementation for search functionality referenced in models (`search/utils.py`) which impacts report generation; 6) Complete workflow admin forms that may contain additional money fields or KPI calculation logic.
