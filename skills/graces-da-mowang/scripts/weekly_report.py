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
from weekly_report_core import (
    BudgetLedger,
    BudgetStateError,
    previous_week_bounds,
    render_weekly_report,
    validate_post_package,
    validate_report,
    weekly_title,
)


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

    validate_post = commands.add_parser("validate-post")
    validate_post.add_argument("--input", required=True, type=Path)

    budget_check = commands.add_parser("budget-check")
    budget_check.add_argument("--state", required=True, type=Path)
    budget_check.add_argument("--week", required=True)
    budget_check.add_argument("--estimated", required=True)

    budget_reserve = commands.add_parser("budget-reserve")
    budget_reserve.add_argument("--state", required=True, type=Path)
    budget_reserve.add_argument("--week", required=True)
    budget_reserve.add_argument("--tool", required=True)
    budget_reserve.add_argument("--estimated-credits", required=True)
    budget_reserve.add_argument("--observed-at", required=True)

    budget_reconcile = commands.add_parser("budget-reconcile")
    budget_reconcile.add_argument("--state", required=True, type=Path)
    budget_reconcile.add_argument("--week", required=True)
    budget_reconcile.add_argument("--reservation-id", required=True)
    budget_reconcile.add_argument("--actual-credits", required=True)
    budget_reconcile.add_argument("--status", required=True, choices=("success", "failure"))
    budget_reconcile.add_argument("--observed-at", required=True)

    commands.add_parser("feishu-preflight")
    upsert = commands.add_parser("feishu-upsert")
    upsert.add_argument("--input", required=True, type=Path)
    upsert.add_argument("--backup-dir", required=True, type=Path)
    return parser


def _load_report(path: Path) -> dict[str, object]:
    report = _load_json_object(path, "report")
    errors = validate_report(report)
    if errors:
        raise ValueError("invalid report: " + "; ".join(errors))
    return report


def _load_json_object(path: Path, label: str) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} input must be readable JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} input must be a JSON object")
    return value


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
    run_date: date | None = None,
) -> int:
    args = _parser().parse_args(argv)
    env = os.environ if env is None else env
    stdout = (lambda text: print(text, file=sys.stdout)) if stdout is None else stdout
    stderr = (lambda text: print(text, file=sys.stderr)) if stderr is None else stderr
    run_date = date.today() if run_date is None else run_date
    try:
        if args.command == "render":
            _, markdown, _ = _render_validated_report(args.input)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(markdown, encoding="utf-8")
            return 0
        if args.command == "validate-post":
            errors = validate_post_package(_load_json_object(args.input, "post package"))
            if errors:
                _status(stderr, action="validate-post", errors=errors, verified=False)
                return 2
            _status(stdout, action="validate-post", verified=True)
            return 0
        if args.command == "budget-check":
            allowed = BudgetLedger(args.state).can_spend(args.week, Decimal(args.estimated))
            _status(stdout, action="budget-check", verified=allowed)
            return 0 if allowed else 2
        if args.command == "budget-reserve":
            reservation_id = BudgetLedger(args.state).reserve(
                args.week,
                args.tool,
                Decimal(args.estimated_credits),
                args.observed_at,
            )
            _status(stdout, action="budget-reserve", reservation_id=reservation_id, verified=True)
            return 0
        if args.command == "budget-reconcile":
            BudgetLedger(args.state).reconcile(
                args.week,
                args.reservation_id,
                Decimal(args.actual_credits),
                args.status,
                args.observed_at,
            )
            _status(stdout, action="budget-reconcile", reservation_id=args.reservation_id, verified=True)
            return 0

        app_id, app_secret, folder_token = _feishu_config(env)
        if args.command == "feishu-preflight":
            client_factory(app_id, app_secret).preflight(folder_token)
            _status(stdout, action="feishu-preflight", verified=True)
            return 0

        report, markdown, title = _render_validated_report(args.input)
        expected_start, expected_end = previous_week_bounds(run_date)
        if (report["week_start"], report["week_end"]) != (expected_start.isoformat(), expected_end.isoformat()):
            raise ValueError("scheduled Feishu upsert requires the previous Monday-Sunday report")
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
