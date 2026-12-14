# Legacy import contract

Fresh-system decision authorized 2026-12-09. Preserve the legacy checkout and its data. The new runtime is modern/ and has its own database.

| Legacy source | CSV field / new model | Review required |
|---|---|---|
| workflow.Organization | --organization existing workspace ID | Create and verify membership first; never trust legacy default organization=1 |
| workflow.Award PK | reference, e.g. LEGACY-AWARD-123 | Stable unique reference per organization; duplicates rejected |
| Award.name | title | Required nonblank name |
| Award.donors -> Stakeholder | donor -> Donor.name | Select verified funding donor; multiple donors require a deliberate allocation, never duplicate full amount |
| Award.amount | amount -> Decimal | Source integer has no cents; do not fabricate precision |
| Award.currency / award_currency | currency | Resolve to explicit uppercase three-letter currency code; no implicit conversion |
| Grant agreement dates | start_date/end_date | ISO YYYY-MM-DD; original Award does not supply these dates, so obtain agreement dates rather than inventing them |
| Award.status | status | Map funded -> active, open/awaiting -> draft, closed -> complete after business review |

Importer scope: grants and named donors only. It is a reviewed CSV bridge, not a generic Django fixture loader. Historical indicators/CollectedData, disaggregation, documents, approvals, histories and user accounts are intentionally not auto-imported: export and map them explicitly before a future importer. The source remains intact.

Dry run validates in a transaction and rolls back, including newly encountered donors. --apply commits only if every row is valid. Invalid dates, currencies, amounts, duplicate references and missing columns reject the batch. Re-running the same file does not duplicate grants; it fails on stable references. Maximum 10,000 rows per batch. Back up before applying; test with a nonproduction copy first.
