# Task 1 report

## Implementation summary

Implemented the deterministic weekly-report core using only Python 3 standard-library modules:

- Monday-to-Sunday prior-week bounds and stable Chinese weekly titles.
- Post-package quality validation, including required publish fields, 5–8 tags, and the six accepted image-rights values with licensed-media source URL checks.
- Report validation and fixed-order Markdown rendering with scalar/list coercion and visible evidence URL lines.
- Atomic JSON budget ledger writes, malformed-state errors, three-call weekly cap, and five-credit weekly cap.

## Files changed

- `skills/graces-da-mowang/scripts/weekly_report_core.py`
- `tests/test_weekly_report_core.py`

## TDD evidence

RED (before production implementation):

```text
python3 -m unittest tests.test_weekly_report_core -v
ModuleNotFoundError: No module named 'weekly_report_core'
```

GREEN (focused suite):

```text
python3 -m unittest tests.test_weekly_report_core -v
Ran 8 tests in 0.002s
OK
```

GREEN (complete discovered suite):

```text
python3 -m unittest discover -s tests -v
Ran 8 tests in 0.002s
OK
```

## Self-review

Checked the public interfaces against the task brief, verified deterministic heading order, preserved source URLs as standalone evidence lines, validated malformed ledger state explicitly, and ran `git diff --check` successfully.

## Concerns

The ledger limits are encoded as three calls and five credits per week, inferred from the acceptance examples because the brief does not expose named constants. Concurrent writers are outside this task's scope; each individual write is atomic via sibling temporary file plus `Path.replace`.

## Fix round 1

Addressed reviewer findings by enforcing prospective caps in `record`, rejecting negative/non-finite and inconsistent ledger state with `BudgetStateError`, rendering the previously omitted `patterns` section, and requiring the tag list itself to contain exactly 5–8 non-empty strings.

Covering tests added in `tests/test_weekly_report_core.py`:

- fourth-call and credit-overflow `record` rejection without persistence;
- malformed negative/non-finite state rejection;
- over-eight and non-string tag rejection;
- non-empty `patterns` heading and content rendering.

RED command and relevant output before fixes:

```text
python3 -m unittest tests.test_weekly_report_core -v
Ran 14 tests in 0.006s
FAILED (failures=6)
```

GREEN command and output after fixes:

```text
python3 -m unittest tests.test_weekly_report_core -v
Ran 14 tests in 0.003s
OK
```

Files changed in this round: `skills/graces-da-mowang/scripts/weekly_report_core.py`, `tests/test_weekly_report_core.py`, and this report.
