# Viral analysis and Feishu weekly report final fix report

Date: 2026-08-21

Base reviewed head: `f93aeffe27f12f6cd8d745c56196825dde37acb4`

## Final review fix wave

### Implemented behavior

- Report validation now accepts only Monday–Sunday seven-day intervals. Local rendering accepts valid historical weeks, while Feishu upsert validates the previous Monday–Sunday against an injected run date before backup or remote-client creation.
- The report's `agentkey` status now validates bounded calls and finite actual credits, a strict refresh boolean, and a non-empty observation time. Rendering includes a dedicated freshness/consumption section and a prominent stale-data banner.
- Xiaohongshu packages now require the hook, title, body, CTA, five to eight non-empty tags, and fully ordered image records. Licensed media requires a syntactically valid HTTP(S) source URL. `validate-post` returns safe JSON without echoing package content.
- The publish reference now defines approved-package, pre-click comparison, and post-publish read-only verification states with complete field comparison and the existing approval/copyright boundaries.
- AgentKey budget accounting now uses an atomic, locked reserve/reconcile ledger. Pending reservations consume estimates, terminal outcomes consume actual charges, billed failures count, over-estimate charges remain persisted, and malformed/unknown/duplicate operations fail closed without resetting state. The check-then-record command was removed.
- Evidence URLs render as Markdown links. Exact-title lookup filters to Docx entries. A structural skill-contract suite covers root routing, ordered Facts/Inferences/Creative slots, budget workflow ordering, and full publish readback fields.
- The ignored Task 6 report now records the intermediate helper-generated cachebuster suffix before the final supported override.

### Changed files

- `skills/graces-da-mowang/scripts/weekly_report_core.py`
- `skills/graces-da-mowang/scripts/weekly_report.py`
- `skills/graces-da-mowang/scripts/feishu_docs.py`
- `skills/graces-da-mowang/references/feishu-weekly-report.md`
- `skills/graces-da-mowang/references/xiaohongshu-quality-gate.md`
- `tests/test_weekly_report_core.py`
- `tests/test_weekly_report_cli.py`
- `tests/test_feishu_docs.py`
- `tests/test_skill_contract.py`
- `.superpowers/sdd/2026-08-21-viral-analysis-feishu-weekly-report/task-6-report.md`
- `.superpowers/sdd/2026-08-21-viral-analysis-feishu-weekly-report/final-fix-report.md`

The numeric base version, existing single cachebuster suffix, marketplace state, install cache, and credentials were not changed.

### TDD RED/GREEN evidence

Baseline before final fixes:

```text
python3 -m unittest discover -s tests -p 'test_*.py' -v
Ran 36 tests in 0.117s
OK
```

Report dates, AgentKey status, post-package validation, and Markdown links:

```text
python3 -m unittest tests.test_weekly_report_core -v
Ran 25 tests in 0.009s
FAILED (failures=16)

python3 -m unittest tests.test_weekly_report_core -v
Ran 25 tests in 0.003s
OK
```

Injected run date and `validate-post` CLI:

```text
python3 -m unittest tests.test_weekly_report_cli -v
Ran 6 tests in 0.171s
FAILED (failures=1, errors=2)

python3 -m unittest tests.test_weekly_report_cli -v
Ran 6 tests in 0.207s
OK
```

Budget reservation and reconciliation core behavior:

```text
python3 -m unittest tests.test_weekly_report_core -v
Ran 27 tests in 0.003s
FAILED (errors=6)

python3 -m unittest tests.test_weekly_report_core -v
Ran 27 tests in 0.006s
OK
```

Budget CLI behavior:

```text
python3 -m unittest \
  tests.test_weekly_report_cli.WeeklyReportCliTests.test_budget_reserve_and_reconcile_cli_persist_auditable_state \
  tests.test_weekly_report_cli.WeeklyReportCliTests.test_budget_reconcile_cli_rejects_unknown_reservation -v
Ran 2 tests in 0.108s
FAILED (failures=2)

python3 -m unittest tests.test_weekly_report_cli -v
Ran 8 tests in 0.359s
OK
```

Feishu Docx filtering and skill/readback contracts:

```text
python3 -m unittest \
  tests.test_feishu_docs.FeishuDocsTests.test_upsert_ignores_same_named_non_docx_folder_entry \
  tests.test_skill_contract -v
Ran 4 tests in 0.003s
FAILED (failures=1, errors=1)

python3 -m unittest tests.test_feishu_docs tests.test_skill_contract -v
Ran 18 tests in 0.001s
OK
```

Feishu reserve-before-call reference:

```text
python3 -m unittest \
  tests.test_skill_contract.SkillContractTests.test_feishu_contract_reserves_before_agentkey_and_reconciles_every_billed_outcome -v
Ran 1 test in 0.000s
FAILED (errors=1)

python3 -m unittest tests.test_skill_contract -v
Ran 4 tests in 0.001s
OK
```

Malformed licensed-media URL self-review regression:

```text
python3 -m unittest \
  tests.test_weekly_report_core.WeeklyReportCoreTests.test_post_package_requires_http_source_url_for_licensed_media -v
Ran 1 test in 0.001s
FAILED (errors=1)

python3 -m unittest \
  tests.test_weekly_report_core.WeeklyReportCoreTests.test_post_package_requires_http_source_url_for_licensed_media -v
Ran 1 test in 0.000s
OK
```

### Final verification

```text
python3 -m unittest discover -s tests -p 'test_*.py' -v
Ran 58 tests in 0.330s
OK

git diff --check
exit 0; no output
```

Offline development smoke:

```text
bash scripts/dev-smoke.sh
pass: 27   fail: 0   skip: 2
All green. Ready to PR.
```

Validators:

```text
python3 /Users/tangxiazhen/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/graces-da-mowang
Skill is valid!

python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
Plugin validation passed: /Users/tangxiazhen/Documents/Codex/2026-08-01/wo/work/graces-da-mowang
```

All tests and smoke checks were offline. No live Feishu or AgentKey calls were made.

### Self-review

- Re-read every final-fix brief item against the diff and tests.
- Confirmed that report dates are validated both structurally and against the scheduled run date at the correct boundary.
- Confirmed that malformed AgentKey data, post-package data, and ledger data fail closed without exposing package bodies or credentials.
- Confirmed reservation persistence occurs while holding a process/thread lock and before any documented external call; reconciliation never rejects an already billed over-cap actual amount.
- Confirmed exact-title matching ignores non-Docx entries while retaining duplicate-Docx stopping behavior.
- Confirmed root routing and the three ordered output slots remain unchanged and discoverable.
- Confirmed no `budget-record` production or operating-reference caller remains.
- Confirmed no version, marketplace, install cache, or credential file changed.

### Concerns

- Live Feishu and AgentKey integration was intentionally not exercised. The first live scheduled run still requires environment-only Feishu credentials, an explicitly authorized target folder, and normal AgentKey billing observations.
- A pending reservation remains charged at its estimate until its billed outcome can be reconciled; this is the intended fail-closed behavior.
