# gemma-review

Status: completed
Model: gemma4:12b-it-qat

The TolaActivity repository is designed as an extension of TolaData, providing a framework for managing project activities, grants, donor reports, and KPIs. It utilizes a multi-layered organizational structure (Organization, Portfolio, WorkflowLevel1) and manages indicators (KPIs) with associated targets and collected data. The system integrates with Elasticsearch for indexing and uses `simple_history` for auditing.

### Purpose and workflows
The system manages the lifecycle of "Workflow Level 1" entities, which represent projects, programs, or activities. It handles the progression from funding (Awards) to data collection (CollectedData).
- **Grants/Funding**: Managed via `workflow.models.Award` (status: open, funded, awaiting, closed) and `workflow.models.Organization` which tracks subscription seat counts and chargebee IDs.
- **KPI/Indicator Tracking**: Defined in `indicators.models.Indicator`, which includes calculation logic (numeric/percentage), directionality (increasing/decreasing), and targets (via `PeriodicTarget`).
- **Reporting/Data Collection**: `indicators.models.CollectedData` records actual values against targets, with support for disaggregation, evidence links, and manual/automatic (TolaTable) updates.

### Evidence-backed findings (5 ranked)
1.  **Outdated Django Version**: `requirements/base.txt` specifies `Django==1.11.17`. This version is End-of-Life (EOL) and lacks modern security updates and features (e.g., native async, improved ORM), posing a significant security and maintenance risk.
2.  **Hardcoded Secret**: `tola/settings/base.py` line 108 contains a hardcoded `SECRET_KEY`. While common in some base files, it poses a risk if committed to public repositories or shared environments.
3.  **Implicit Money Handling**: `indicators.models.Indicator` and `CollectedData` use `DecimalField` with 4 decimal places for `actuals`, `lop_target`, and `achieved`. While appropriate for many currencies, there is no explicit currency internationalization or rounding logic shown in the models for multi-currency reports.
4.  **Potential Multi-tenancy Leakage**: `WorkflowLevel1` has a `user_access` many-to-many field, but `CollectedData` and `Indicator` relate to it via many-to-many/foreign keys without explicit tenant-level scoping in the shown manager logic (e.g., `CollectedDataManager`).
5.  **Limited KPI Aggregation**: The `Indicator.objects` manager is referenced but not fully visible. The current `CollectedData` model saves `achieved` values but doesn't appear to automatically aggregate multi-source `CollectedData` into a single `Indicator.actuals` field in the `save` method.

### Replacement design
- **Upgrade Foundation**: Transition to Django 4.2+ LTS to utilize modern ORM features and security patches.
- **Decoupled Secrets**: Move `SECRET_KEY` and other sensitive configs (Chargebee IDs) to environment variables using `python-decouple` or `django-environ`.
- **Unified Money Model**: Introduce a standard Currency/Amount model or use `DecimalField` with a mandatory `Currency` FK on all financial fields (Award, Target, Actual) to ensure consistent reporting.
- **Explicit Multi-tenancy**: Implement a `Tenant` model or use a global `Organization` FK on all data models (`Indicator`, `CollectedData`) to ensure row-level security.
- **Automated KPI Aggregation**: Update `CollectedData.save()` to trigger a recalculation of the parent `Indicator.actuals` based on specified `actual_formula`.

### Verification limits
- I did not verify the logic for `actual_formula` as it is a `CharField` and would require seeing the service layer or a parser.
- I did not verify the database migration history to see if `Award` or `Organization` have been modified frequently.
- I did not verify the contents of `indicator_manager.py` or `indicator_manager` class logic.
- I did not verify `WorkflowLevel2` as it was not in the requested read scope.
- I did not verify the actual contents of `DisaggregationValue` or `SiteProfile` models.
