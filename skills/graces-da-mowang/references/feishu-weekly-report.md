# Feishu weekly-report operating mode

Use this operating mode for the Monday weekly report. The default schedule is every Monday at 09:00 in the `Asia/Shanghai` timezone, covering the previous Monday through Sunday and producing a seven-day forward plan. Keep report content separated into Facts, Inferences, and Creative; label stale data and its observation date when AgentKey cannot be refreshed.

## Setup and access

Use a dedicated Feishu application and a folder for weekly reports. Grant the application and human collaborators only the permissions needed for that folder; do not request broad workspace access. Configure credentials outside chat with these environment-variable names only:

- `FEISHU_APP_ID`
- `FEISHU_APP_SECRET`
- `FEISHU_WEEKLY_REPORT_FOLDER_TOKEN`

Never print, paste, or place actual credential values in a report, command, or example.

## Research budget

For each report week, cap AgentKey use at **3 calls** and **5 credits**. Before a paid call, check the remaining budget; record the actual call and credits after it succeeds. If the cap is reached, stop live research and complete the report from dated existing evidence with a stale-data label.

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py budget-check --state <budget-state.json> --week <YYYY-MM-DD> --estimated <credits>
python3 skills/graces-da-mowang/scripts/weekly_report.py budget-record --state <budget-state.json> --week <YYYY-MM-DD> --tool <agentkey-tool> --credits <credits> --observed-at <ISO-8601>
```

## Generate and publish

Validate and render the report JSON before any Feishu action, then preflight the configured folder. Keep the generated Markdown backup.

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py render --input <report.json> --output <report.md>
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-upsert --input <report.json> --backup-dir <backup-directory>
```

The upsert uses one deterministic title per account and Monday–Sunday interval. It creates a document when that exact title is absent, updates it when exactly one match exists, and stops when duplicate exact titles exist.

Stop instead of publishing on invalid report input, missing configuration, failed folder preflight, an exhausted or malformed budget ledger, duplicate titles, or a remote Feishu error. Preserve the local backup and report the failure without credentials or remote response details.
