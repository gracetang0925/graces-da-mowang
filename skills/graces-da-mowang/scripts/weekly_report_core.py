"""Deterministic weekly-report primitives used by the Feishu workflow."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import os


def previous_week_bounds(today: date) -> tuple[date, date]:
    this_monday = today - timedelta(days=today.weekday())
    end = this_monday - timedelta(days=1)
    return end - timedelta(days=6), end


def weekly_title(account: str, start: date, end: date) -> str:
    return f"小红书运营周报｜{account.strip()}｜{start.isoformat()}—{end.isoformat()}"


_RIGHTS = {"user_owned", "original", "ai_generated", "official_media", "public_domain", "open_license"}


def validate_post_package(package: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for key in ("title", "body", "cta"):
        if not isinstance(package.get(key), str) or not package[key].strip():
            errors.append(f"{key}: required")
    tags = package.get("tags")
    if not isinstance(tags, list) or not (5 <= len(tags) <= 8) or any(not isinstance(x, str) or not x.strip() for x in tags):
        errors.append("tags: require 5-8 non-empty tags")
    images = package.get("images")
    if not isinstance(images, list) or not images:
        errors.append("images: required")
    else:
        for image in images:
            if not isinstance(image, dict):
                errors.append("images: each image must be an object")
                continue
            rights = image.get("rights")
            if rights not in _RIGHTS:
                errors.append("images: unknown rights")
            if rights in {"official_media", "public_domain", "open_license"} and not str(image.get("source_url", "")).strip():
                errors.append("images: source_url required for licensed media")
    return errors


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
    if not isinstance(report.get("agentkey"), dict):
        errors.append("agentkey: required")
    return errors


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
    lines = [f"# {weekly_title(str(report.get('account', '')), date.fromisoformat(str(report.get('week_start', '1970-01-01'))), date.fromisoformat(str(report.get('week_end', '1970-01-01'))))}"]
    for heading, key in _REPORT_SECTIONS:
        lines.extend((f"## {heading}", ""))
        for item in _lines(report.get(key, "（无）")):
            prefix = "- " if isinstance(report.get(key), (list, tuple, dict)) else ""
            lines.append(prefix + item)
        for url in _evidence_urls(report.get(key)):
            lines.append(f"证据来源: {url}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class BudgetStateError(ValueError):
    pass


class BudgetLedger:
    MAX_CALLS = 3
    MAX_CREDITS = Decimal("5")

    def __init__(self, path: Path):
        self.path = Path(path)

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
                if not isinstance(calls, int) or calls < 0:
                    raise ValueError
                credits = Decimal(str(state.get("credits", "0")))
                if not credits.is_finite() or credits < 0:
                    raise ValueError
                if len(state["records"]) != calls:
                    raise ValueError
                record_total = Decimal("0")
                for record in state["records"]:
                    if not isinstance(record, dict):
                        raise ValueError
                    record_credits = Decimal(str(record.get("credits")))
                    if not record_credits.is_finite() or record_credits < 0:
                        raise ValueError
                    record_total += record_credits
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
        state = self._read()["weeks"].get(week_key, {"calls": 0, "credits": "0", "records": []})
        return state["calls"] < self.MAX_CALLS and Decimal(str(state["credits"])) + estimated <= self.MAX_CREDITS

    def record(self, week_key: str, tool: str, credits: Decimal, observed_at: str) -> None:
        try:
            credits = Decimal(credits)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise BudgetStateError("credits must be a Decimal") from exc
        if not credits.is_finite() or credits < 0:
            raise BudgetStateError("credits must be finite and non-negative")
        data = self._read()
        state = data["weeks"].setdefault(week_key, {"calls": 0, "credits": "0", "records": []})
        current_credits = Decimal(str(state["credits"]))
        if state["calls"] >= self.MAX_CALLS or current_credits + credits > self.MAX_CREDITS:
            raise BudgetStateError(f"weekly budget exceeded: {week_key}")
        state["calls"] += 1
        state["credits"] = str(current_credits + credits)
        state["records"].append({"tool": str(tool), "credits": str(credits), "observed_at": str(observed_at)})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(self.path.name + f".{os.getpid()}.tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(self.path)
