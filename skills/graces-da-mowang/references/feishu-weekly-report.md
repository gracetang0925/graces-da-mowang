# Feishu weekly-report operating mode

Use this operating mode for the Monday weekly report. The default schedule is every Monday at 09:00 in the `Asia/Shanghai` timezone, covering the previous Monday through Sunday and producing a seven-day forward plan. Keep report content separated into Facts, Inferences, and Creative; label stale data and its observation date when AgentKey cannot be refreshed.

## Setup and access

Use a dedicated Feishu application and a folder for weekly reports. Grant the application and human collaborators only the permissions needed for that folder; do not request broad workspace access. Configure credentials outside chat with these environment-variable names only:

- `FEISHU_APP_ID`
- `FEISHU_APP_SECRET`
- `FEISHU_WEEKLY_REPORT_FOLDER_TOKEN`

Never print, paste, or place actual credential values in a report, command, or example.

## Research budget

For each report week, cap AgentKey use at **3 calls** and **5 credits**. Use the reservation ID as the audit link between the local ledger and one external call. Do not use a check-then-record sequence.

1. Before every paid call, run `budget-reserve`. It atomically checks the cap and persists a pending call with the estimate.
2. Only after reservation succeeds, make the corresponding AgentKey `execute_tool` call.
3. Run `budget-reconcile` for every billed success or failure, using the returned reservation ID, actual credits, terminal status, and observation time. Failed calls count whenever they are billed. If the actual charge exceeds the estimate, record it unchanged; the ledger then fails closed for future calls.

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py budget-check --state <budget-state.json> --week <YYYY-MM-DD> --estimated <credits>
python3 skills/graces-da-mowang/scripts/weekly_report.py budget-reserve --state <budget-state.json> --week <YYYY-MM-DD> --tool <agentkey-tool> --estimated-credits <credits> --observed-at <ISO-8601>
python3 skills/graces-da-mowang/scripts/weekly_report.py budget-reconcile --state <budget-state.json> --week <YYYY-MM-DD> --reservation-id <reservation-id> --actual-credits <credits> --status <success-or-failure> --observed-at <ISO-8601>
```

Pending reservations count as one call and consume their estimates. Reconciled reservations consume actual credits. If the cap is reached, a reservation is left pending because billing cannot be determined, or the ledger is malformed, stop live research and complete the report from dated existing evidence with a stale-data label. Never put AgentKey or Feishu credentials in these arguments.

## Generate and publish

Validate and render the report JSON before any Feishu action, then preflight the configured folder. Keep the generated Markdown backup.

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py render --input <report.json> --output <report.md>
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-upsert --input <report.json> --backup-dir <backup-directory>
```

The report JSON must include AgentKey calls, actual credits, refresh status, and observation time. The upsert accepts only the previous Monday–Sunday relative to its run date and uses one deterministic title per account and interval. It creates a document when that exact Docx title is absent, updates it when exactly one Docx match exists, ignores same-named non-Docx entries, and stops when multiple same-named Docx files exist. Local `render` remains available for any valid historical Monday–Sunday report.

Stop instead of publishing on invalid report input, missing configuration, failed folder preflight, an exhausted or malformed budget ledger, duplicate titles, or a remote Feishu error. Preserve the local backup and report the failure without credentials or remote response details.
