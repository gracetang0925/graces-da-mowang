"""Dependency-free command line orchestration for weekly Feishu reports."""

from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sys
import time
from typing import Callable, Mapping

from feishu_docs import FeishuApiError, FeishuDocsClient, UrllibTransport
from weekly_report_core import BudgetLedger, BudgetStateError, render_weekly_report, validate_report, weekly_title


StatusWriter = Callable[[str], None]
ClientFactory = Callable[[str, str], FeishuDocsClient]


def _default_client(app_id: str, app_secret: str) -> FeishuDocsClient:
    return FeishuDocsClient(app_id, app_secret, transport=UrllibTransport(), sleep=time.sleep)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create and publish a weekly Feishu report.")
    commands = parser.add_subparsers(dest="command", required=True)

    render = commands.add_parser("render")
    render.add_argument("--input", required=True, type=Path)
    render.add_argument("--output", required=True, type=Path)

    budget_check = commands.add_parser("budget-check")
    budget_check.add_argument("--state", required=True, type=Path)
    budget_check.add_argument("--week", required=True)
    budget_check.add_argument("--estimated", required=True)

    budget_record = commands.add_parser("budget-record")
    budget_record.add_argument("--state", required=True, type=Path)
    budget_record.add_argument("--week", required=True)
    budget_record.add_argument("--tool", required=True)
    budget_record.add_argument("--credits", required=True)
    budget_record.add_argument("--observed-at", required=True)

    commands.add_parser("feishu-preflight")
    upsert = commands.add_parser("feishu-upsert")
    upsert.add_argument("--input", required=True, type=Path)
    upsert.add_argument("--backup-dir", required=True, type=Path)
    return parser


def _load_report(path: Path) -> dict[str, object]:
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("report input must be readable JSON") from exc
    if not isinstance(report, dict):
        raise ValueError("report input must be a JSON object")
    errors = validate_report(report)
    if errors:
        raise ValueError("invalid report: " + "; ".join(errors))
    return report


def _render_validated_report(path: Path) -> tuple[dict[str, object], str, str]:
    report = _load_report(path)
    try:
        title = weekly_title(str(report["account"]), date.fromisoformat(str(report["week_start"])), date.fromisoformat(str(report["week_end"])))
        return report, render_weekly_report(report), title
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("report week dates must be ISO dates") from exc


def _feishu_config(env: Mapping[str, str]) -> tuple[str, str, str]:
    app_id = env.get("FEISHU_APP_ID", "").strip()
    app_secret = env.get("FEISHU_APP_SECRET", "").strip()
    folder_token = env.get("FEISHU_WEEKLY_REPORT_FOLDER_TOKEN", "").strip()
    if not app_id:
        raise ValueError("missing required Feishu configuration: FEISHU_APP_ID")
    if not app_secret:
        raise ValueError("missing required Feishu application credential")
    if not folder_token:
        raise ValueError("missing required Feishu weekly-report folder token")
    return app_id, app_secret, folder_token


def _status(writer: StatusWriter, **fields: object) -> None:
    writer(json.dumps(fields, ensure_ascii=False, sort_keys=True))


def main(
    argv: list[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    client_factory: ClientFactory = _default_client,
    stdout: StatusWriter | None = None,
    stderr: StatusWriter | None = None,
) -> int:
    args = _parser().parse_args(argv)
    env = os.environ if env is None else env
    stdout = (lambda text: print(text, file=sys.stdout)) if stdout is None else stdout
    stderr = (lambda text: print(text, file=sys.stderr)) if stderr is None else stderr
    try:
        if args.command == "render":
            _, markdown, _ = _render_validated_report(args.input)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(markdown, encoding="utf-8")
            return 0
        if args.command == "budget-check":
            allowed = BudgetLedger(args.state).can_spend(args.week, Decimal(args.estimated))
            _status(stdout, action="budget-check", verified=allowed)
            return 0 if allowed else 2
        if args.command == "budget-record":
            BudgetLedger(args.state).record(args.week, args.tool, Decimal(args.credits), args.observed_at)
            _status(stdout, action="budget-record", verified=True)
            return 0

        app_id, app_secret, folder_token = _feishu_config(env)
        if args.command == "feishu-preflight":
            client_factory(app_id, app_secret).preflight(folder_token)
            _status(stdout, action="feishu-preflight", verified=True)
            return 0

        report, markdown, title = _render_validated_report(args.input)
        backup_path = args.backup_dir / f"weekly-report-{report['week_start']}_{report['week_end']}.md"
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(markdown, encoding="utf-8")
        result = client_factory(app_id, app_secret).upsert_markdown(folder_token, title, markdown)
        _status(
            stdout,
            action=result.action,
            document_id=result.document_id,
            title=title,
            backup_path=str(backup_path),
            verified=True,
        )
        return 0
    except (ValueError, BudgetStateError, InvalidOperation, OSError) as exc:
        stderr(f"configuration or validation error: {exc}")
        return 2
    except (FeishuApiError, RuntimeError):
        stderr("remote Feishu operation failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
