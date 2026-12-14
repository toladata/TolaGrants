# bcode / Alderaan evaluation — 2026-12-09

## Method

First installed and verified bcode 0.5.1, then ran a real TolaActivity review through the native app's authenticated backend and Alderaan. Wrote an independent repository review before evaluating the model response (independent-review.md). Preserved review summaries under reviews/ with the committed legacy secret redacted. No cloud tokens were used. Original project code and its real Git index were not changed.

The tests below are a narrow supervised evaluation, not training the model weights or evidence of general parity with Codex. Supervisor-created foundations and acceptance tests are distinguished from agent-authored code.

## Review comparison

| Pass | Model / context | Result | Assessment |
|---|---|---|---|
| Baseline | Qwen3.5 9B / 16K, installed 0.5.1 | Completed | Failed quality bar: read ~87 KB of model files, lost task scope, invented missing imports and invalid uuid/datetime advice, omitted major dependency risks. |
| Bounded retry | Qwen / 16K | Failed | Harness rejected read-only sed calls; this was an evaluation harness limitation, not solely a model failure. |
| Bounded reads allowed | Qwen / 16K | Needs review | Internal compaction summaries appeared in the answer; model lost scope and asked to continue. |
| Larger context + filtering | Qwen / 32K, patched runner | Failed after attempting review.txt | Better concrete facts (Award integer money, old Django, committed secret), but draft invented historical-records defects, conflated status/KPI semantics and quoted a secret despite instructions. Not accepted. |
| Explicit corrective feedback | Qwen / 32K | Completed | Improved supervised synthesis and no invented import advice. Still conflated parts of legacy and new design. Feedback supplied the factual findings, so this is not an independent benchmark pass. |
| Alternate installed model | Gemma4 12B IT QAT / 32K | Completed | Some useful findings, but recommended obsolete Django 4.2+, inferred tenant safety from fields, and speculated about aggregation. No default model switch justified. |

Compared with the independent review, neither small local model is ready to approve an architectural/security review on its own. The practical improvement is a bounded task + independent acceptance tests + human/Codex review loop. Keep Qwen local-first for these supervised tasks; never treat “completed” as proof that its claims are correct.

## bcode improvements

- Snapshot tracked files separately from nonignored new files (0.5.1); real TolaActivity layout reproduced and fixed.
- 32K Ollama profile and runtime context metadata (0.5.2), replacing the 16K profile. Existing base model weights remain unchanged.
- Persistent prompt guidance: bounded reads, evidence, original scope, verified imports, functional defects vs style.
- Exclude OpenCode summary/compaction messages from visible task answers and task completion decisions; usage accounting still includes their tokens.
- Regression tests for snapshot handling and compaction filtering; whole bcode suite: 150 passed, 4 optional integrations skipped.

## Actual agent-authored application changes

The supervisor built the Django integration, domain models, UI, import pipeline and independent tests. Through the bcode runner on Alderaan, Qwen implemented modern/grants/metrics.py in an isolated worktree with approvals limited to that file and the test command.

1. Before implementation: 14 independent KPI acceptance tests failed on explicit stubs.
2. First implementation had a duplicate stub overriding progress(); bcode observed the failures and repaired it.
3. Original 14 tests passed, but supervisor review found unwanted rounding of averages.
4. Supervisor added a precision regression (1.01 and 1.02 must average to 1.015): 1 failed, 14 passed.
5. bcode fixed the exact one-line defect; reviewed diff was applied. All 15 KPI tests pass, including empty data, unknown aggregation, increasing/decreasing targets, overachievement and Decimal precision.

Agent run IDs: KLXWKxAa (initial module), rKRHX1XK (precision correction). Raw run records remain in /tmp/tola-implement-metrics and /tmp/tola-implement-precision on the development machine; they are not part of deployment.

## Standards and remaining deployment verification

Read memory://buildly/standards through the configured local Buildly MCP server. Network bb-agent.home endpoint timed out. buildly_get_current_work_context returned not authenticated, so no Labs product/issue was claimed or updated. Repository includes retrieved standards, decision record, documentation, Ruff configuration and pytest coverage. Buildly MCP Definition of Done checklist is run separately after verification; it is a checklist, not an independent test engine.

This fresh app has been exercised on SQLite and local Chrome. No public deployment, production database migration, PostgreSQL integration run or mail delivery occurred. Legacy import currently supports mapped grants and donors only. Broader legacy records require explicit mapping and future import adapters.

Final application verification: 40 tests passed with 86.78% coverage; full browser acceptance passed. See verification.md and buildly-dod.json for exact scope.
