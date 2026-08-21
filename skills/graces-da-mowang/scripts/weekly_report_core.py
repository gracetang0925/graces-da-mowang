"""Deterministic weekly-report primitives used by the Feishu workflow."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
import os
import threading
from urllib.parse import urlparse
import uuid


def previous_week_bounds(today: date) -> tuple[date, date]:
    this_monday = today - timedelta(days=today.weekday())
    end = this_monday - timedelta(days=1)
    return end - timedelta(days=6), end


def weekly_title(account: str, start: date, end: date) -> str:
    return f"小红书运营周报｜{account.strip()}｜{start.isoformat()}—{end.isoformat()}"


_RIGHTS = {"user_owned", "original", "ai_generated", "official_media", "public_domain", "open_license"}


def validate_post_package(package: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for key in ("hook", "title", "body", "cta"):
        if not isinstance(package.get(key), str) or not package[key].strip():
            errors.append(f"{key}: required")
    hook = package.get("hook")
    body = package.get("body")
    if isinstance(hook, str) and hook.strip() and isinstance(body, str) and body.strip():
        opening_lines = [line.strip() for line in body.splitlines() if line.strip()][:3]
        if not any(hook.strip() in line for line in opening_lines):
            errors.append("hook: must appear within first three non-empty body lines")
    tags = package.get("tags")
    if not isinstance(tags, list) or not (5 <= len(tags) <= 8) or any(not isinstance(x, str) or not x.strip() for x in tags):
        errors.append("tags: require 5-8 non-empty tags")
    images = package.get("images")
    if not isinstance(images, list) or not images:
        errors.append("images: required")
    else:
        orders: list[int] = []
        for image in images:
            if not isinstance(image, dict):
                errors.append("images: each image must be an object")
                continue
            order = image.get("order")
            if type(order) is not int or order <= 0:
                errors.append("images: order must be a positive integer")
            else:
                orders.append(order)
            for field in ("role", "path"):
                if not isinstance(image.get(field), str) or not image[field].strip():
                    errors.append(f"images: {field} required")
            rights = image.get("rights")
            if rights not in _RIGHTS:
                errors.append("images: unknown rights")
            if rights in {"official_media", "public_domain", "open_license"}:
                source_url = image.get("source_url")
                if not _is_http_url(source_url):
                    errors.append("images: source_url must be an http(s) URL for licensed media")
        if len(orders) == len(images) and sorted(orders) != list(range(1, len(images) + 1)):
            errors.append("images: order must be unique and contiguous from 1")
    return errors


def _is_http_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlparse(value)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


_REPORT_SECTIONS = (
    ("本周一句话结论", "summary"), ("账号核心数据", "account_metrics"),
    ("本周内容表现排行", "content_ranking"), ("高表现候选样本", "viral_samples"),
    ("模式与规律", "patterns"), ("账号定位问题及证据", "positioning"), ("继续 / 停止 / 开始", "actions"),
    ("下周 7 天选题", "next_week_plan"), ("实验设计", "experiments"),
    ("事实", "facts"), ("推断", "inferences"), ("创意", "creative"),
    ("数据缺失、风险与置信度", "limitations"),
)


def validate_report(report: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for key in ("account", "week_start", "week_end", "summary", "facts", "inferences", "creative"):
        if key not in report:
            errors.append(f"{key}: required")
    for key in ("account_metrics", "content_ranking", "viral_samples", "patterns", "positioning", "next_week_plan", "experiments", "limitations"):
        if key not in report:
            errors.append(f"{key}: required")
    actions = report.get("actions")
    if not isinstance(actions, dict) or any(k not in actions for k in ("continue", "stop", "start")):
        errors.append("actions: require continue, stop, start")
    start = _report_date(report, "week_start", errors)
    end = _report_date(report, "week_end", errors)
    if start is not None and start.weekday() != 0:
        errors.append("week_start: must be Monday")
    if end is not None and end.weekday() != 6:
        errors.append("week_end: must be Sunday")
    if start is not None and end is not None and end - start != timedelta(days=6):
        errors.append("report week: must span seven inclusive days")
    agentkey = report.get("agentkey")
    if not isinstance(agentkey, dict):
        errors.append("agentkey: required")
    else:
        calls = agentkey.get("calls")
        if type(calls) is not int or not 0 <= calls <= BudgetLedger.MAX_CALLS:
            errors.append("agentkey: calls must be an integer from 0 to 3")
        try:
            credits = Decimal(str(agentkey.get("credits")))
        except (InvalidOperation, TypeError, ValueError):
            credits = None
        if credits is None or not credits.is_finite() or not Decimal("0") <= credits <= BudgetLedger.MAX_CREDITS:
            errors.append("agentkey: credits must be a finite decimal from 0 to 5")
        if type(agentkey.get("refreshed")) is not bool:
            errors.append("agentkey: refreshed must be boolean")
        observed_at = agentkey.get("observed_at")
        if not isinstance(observed_at, str) or not observed_at.strip():
            errors.append("agentkey: observed_at required")
    return errors


def _report_date(report: dict[str, object], key: str, errors: list[str]) -> date | None:
    value = report.get(key)
    if not isinstance(value, str):
        if key in report:
            errors.append(f"{key}: must be an ISO date")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        errors.append(f"{key}: must be an ISO date")
        return None


def _lines(value: object) -> list[str]:
    if isinstance(value, dict):
        result = []
        for key, item in value.items():
            result.extend(_lines(f"{key}: {item}"))
        return result
    if isinstance(value, (list, tuple)):
        result = []
        for item in value:
            result.extend(_lines(item))
        return result or ["（无）"]
    text = str(value) if value is not None else ""
    return text.splitlines() or ["（无）"]


def _evidence_urls(value: object) -> list[str]:
    if isinstance(value, dict):
        found = []
        for key, item in value.items():
            if key in {"source_url", "url", "evidence_url"} and str(item).strip():
                found.append(str(item).strip())
            else:
                found.extend(_evidence_urls(item))
        return found
    if isinstance(value, (list, tuple)):
        found = []
        for item in value:
            found.extend(_evidence_urls(item))
        return found
    return []


def render_weekly_report(report: dict[str, object]) -> str:
    agentkey = report["agentkey"]
    lines = [
        f"# {weekly_title(str(report.get('account', '')), date.fromisoformat(str(report.get('week_start', '1970-01-01'))), date.fromisoformat(str(report.get('week_end', '1970-01-01'))))}",
        "",
    ]
    if not agentkey["refreshed"]:
        lines.extend(("> **本周高表现样本未刷新**", ""))
    lines.extend((
        "## 数据新鲜度与 AgentKey 消耗",
        "",
        f"- 调用次数: {agentkey['calls']}",
        f"- 实际 credits: {agentkey['credits']}",
        f"- 刷新状态: {'已刷新' if agentkey['refreshed'] else '未刷新'}",
        f"- 观察时间: {agentkey['observed_at']}",
        "",
    ))
    for heading, key in _REPORT_SECTIONS:
        lines.extend((f"## {heading}", ""))
        for item in _lines(report.get(key, "（无）")):
            prefix = "- " if isinstance(report.get(key), (list, tuple, dict)) else ""
            lines.append(prefix + item)
        for url in _evidence_urls(report.get(key)):
            lines.append(f"证据来源: [原帖]({url})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class BudgetStateError(ValueError):
    pass


_BUDGET_LOCKS: dict[Path, threading.Lock] = {}
_BUDGET_LOCKS_GUARD = threading.Lock()


class BudgetLedger:
    MAX_CALLS = 3
    MAX_CREDITS = Decimal("5")

    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def _locked(self):
        resolved = self.path.resolve()
        with _BUDGET_LOCKS_GUARD:
            thread_lock = _BUDGET_LOCKS.setdefault(resolved, threading.Lock())
        with thread_lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lock_path = self.path.with_name(self.path.name + ".lock")
            with lock_path.open("a+", encoding="utf-8") as lock_file:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _read(self) -> dict:
        if not self.path.exists():
            return {"weeks": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("weeks"), dict):
                raise ValueError
            for week, state in data["weeks"].items():
                if not isinstance(week, str) or not isinstance(state, dict):
                    raise ValueError
                if not isinstance(state.get("records"), list):
                    raise ValueError
                calls = state.get("calls")
                if type(calls) is not int or not 0 <= calls <= self.MAX_CALLS:
                    raise ValueError
                credits = Decimal(str(state.get("credits", "0")))
                if not credits.is_finite() or credits < 0:
                    raise ValueError
                if len(state["records"]) != calls:
                    raise ValueError
                record_total = Decimal("0")
                reservation_ids: set[str] = set()
                for record in state["records"]:
                    if not isinstance(record, dict):
                        raise ValueError
                    reservation_id = record.get("reservation_id")
                    if not isinstance(reservation_id, str) or not reservation_id or reservation_id in reservation_ids:
                        raise ValueError
                    reservation_ids.add(reservation_id)
                    if not isinstance(record.get("tool"), str) or not record["tool"].strip():
                        raise ValueError
                    if not isinstance(record.get("reserved_at"), str) or not record["reserved_at"].strip():
                        raise ValueError
                    estimated = Decimal(str(record.get("estimated_credits")))
                    if not estimated.is_finite() or estimated < 0 or estimated > self.MAX_CREDITS:
                        raise ValueError
                    status = record.get("status")
                    if status == "pending":
                        if record.get("actual_credits") is not None or record.get("reconciled_at") is not None:
                            raise ValueError
                        record_total += estimated
                    elif status in {"success", "failure"}:
                        actual = Decimal(str(record.get("actual_credits")))
                        if not actual.is_finite() or actual < 0:
                            raise ValueError
                        if not isinstance(record.get("reconciled_at"), str) or not record["reconciled_at"].strip():
                            raise ValueError
                        record_total += actual
                    else:
                        raise ValueError
                if record_total != credits:
                    raise ValueError
            return data
        except (OSError, json.JSONDecodeError, ValueError, InvalidOperation, TypeError) as exc:
            raise BudgetStateError(f"malformed budget state: {self.path}") from exc

    def can_spend(self, week_key: str, estimated: Decimal) -> bool:
        try:
            estimated = Decimal(estimated)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("estimated must be a Decimal") from exc
        if not estimated.is_finite():
            raise BudgetStateError("estimated must be finite")
        if estimated < 0:
            raise ValueError("estimated must be non-negative")
        with self._locked():
            state = self._read()["weeks"].get(week_key, {"calls": 0, "credits": "0", "records": []})
            return state["calls"] < self.MAX_CALLS and Decimal(str(state["credits"])) + estimated <= self.MAX_CREDITS

    def reserve(self, week_key: str, tool: str, estimated_credits: Decimal, observed_at: str) -> str:
        estimated = self._budget_decimal(estimated_credits, "estimated_credits")
        self._require_text(week_key, "week_key")
        self._require_text(tool, "tool")
        self._require_text(observed_at, "observed_at")
        with self._locked():
            data = self._read()
            state = data["weeks"].setdefault(week_key, {"calls": 0, "credits": "0", "records": []})
            current_credits = Decimal(str(state["credits"]))
            if state["calls"] >= self.MAX_CALLS or current_credits + estimated > self.MAX_CREDITS:
                raise BudgetStateError(f"weekly budget exceeded: {week_key}")
            reservation_id = uuid.uuid4().hex
            state["records"].append({
                "reservation_id": reservation_id,
                "tool": tool,
                "estimated_credits": str(estimated),
                "actual_credits": None,
                "status": "pending",
                "reserved_at": observed_at,
                "reconciled_at": None,
            })
            state["calls"] += 1
            state["credits"] = str(current_credits + estimated)
            self._write(data)
            return reservation_id

    def reconcile(
        self,
        week_key: str,
        reservation_id: str,
        actual_credits: Decimal,
        status: str,
        observed_at: str,
    ) -> None:
        actual = self._budget_decimal(actual_credits, "actual_credits")
        self._require_text(week_key, "week_key")
        self._require_text(reservation_id, "reservation_id")
        self._require_text(observed_at, "observed_at")
        if status not in {"success", "failure"}:
            raise BudgetStateError("status must be success or failure")
        with self._locked():
            data = self._read()
            state = data["weeks"].get(week_key)
            if state is None:
                raise BudgetStateError(f"unknown budget reservation: {reservation_id}")
            record = next((item for item in state["records"] if item["reservation_id"] == reservation_id), None)
            if record is None:
                raise BudgetStateError(f"unknown budget reservation: {reservation_id}")
            if record["status"] != "pending":
                raise BudgetStateError(f"duplicate budget reconciliation: {reservation_id}")
            record["actual_credits"] = str(actual)
            record["status"] = status
            record["reconciled_at"] = observed_at
            state["credits"] = str(sum(
                Decimal(str(item["estimated_credits"] if item["status"] == "pending" else item["actual_credits"]))
                for item in state["records"]
            ))
            self._write(data)

    def _write(self, data: dict) -> None:
        temp = self.path.with_name(self.path.name + f".{os.getpid()}.{uuid.uuid4().hex}.tmp")
        try:
            with temp.open("w", encoding="utf-8") as output:
                output.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
                output.flush()
                os.fsync(output.fileno())
            temp.replace(self.path)
        except OSError as exc:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
            raise BudgetStateError(f"cannot persist budget state: {self.path}") from exc

    @staticmethod
    def _budget_decimal(value: Decimal, label: str) -> Decimal:
        try:
            result = Decimal(value)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise BudgetStateError(f"{label} must be a Decimal") from exc
        if not result.is_finite() or result < 0:
            raise BudgetStateError(f"{label} must be finite and non-negative")
        return result

    @staticmethod
    def _require_text(value: str, label: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise BudgetStateError(f"{label} must be non-empty")
