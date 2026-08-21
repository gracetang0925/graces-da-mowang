import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "graces-da-mowang" / "scripts"))

from weekly_report_core import (
    BudgetLedger,
    BudgetStateError,
    previous_week_bounds,
    render_weekly_report,
    validate_post_package,
    validate_report,
    weekly_title,
)


class WeeklyReportCoreTests(unittest.TestCase):
    def test_previous_week_bounds_uses_monday_to_sunday(self):
        self.assertEqual(
            previous_week_bounds(date(2026, 8, 24)),
            (date(2026, 8, 17), date(2026, 8, 23)),
        )

    def test_weekly_title_is_stable(self):
        self.assertEqual(
            weekly_title("文科生挑战AI世界", date(2026, 8, 17), date(2026, 8, 23)),
            "小红书运营周报｜文科生挑战AI世界｜2026-08-17—2026-08-23",
        )

    @staticmethod
    def valid_post_package():
        return {
            "title": "文科生第一次做 AI Agent",
            "body": "我以为 Agent 只是聊天机器人。\n真正动手后才发现差别在这里。",
            "cta": "收藏后一起完成第一个 Agent。",
            "tags": ["AI学习", "AI Agent", "文科生", "零基础", "效率工具"],
            "images": [{"path": "cover.png", "rights": "ai_generated", "source_url": ""}],
        }

    def test_post_package_reports_every_missing_publish_field(self):
        errors = validate_post_package({"title": "", "body": "", "cta": "", "tags": [], "images": []})
        self.assertTrue({"title", "body", "cta", "tags", "images"} <= {e.split(":", 1)[0] for e in errors})

    def test_post_package_rejects_unknown_image_rights(self):
        package = self.valid_post_package()
        package["images"][0]["rights"] = "unknown"
        self.assertTrue(any(e.startswith("images:") for e in validate_post_package(package)))

    def test_post_package_rejects_more_than_eight_tags_even_when_valid_tags_exist(self):
        package = self.valid_post_package()
        package["tags"] = package["tags"] + ["额外标签", "第九标签", "第十标签", "第十一标签"]
        self.assertTrue(any(e.startswith("tags:") for e in validate_post_package(package)))

    def test_post_package_rejects_non_string_tag_entries(self):
        package = self.valid_post_package()
        package["tags"] = package["tags"] + [None]
        self.assertTrue(any(e.startswith("tags:") for e in validate_post_package(package)))

    @staticmethod
    def valid_report():
        return {
            "account": "文科生挑战AI世界", "week_start": "2026-08-17", "week_end": "2026-08-23",
            "summary": "本周应聚焦零基础 Agent 实践。", "account_metrics": [], "content_ranking": [],
            "viral_samples": [], "patterns": [], "positioning": [],
            "actions": {"continue": [], "stop": [], "start": []}, "next_week_plan": [], "experiments": [],
            "limitations": ["公开互动数据不完整"], "facts": [], "inferences": [], "creative": [],
            "agentkey": {"calls": 0, "credits": "0", "refreshed": False},
        }

    def test_report_requires_facts_inferences_and_creative_sections(self):
        report = self.valid_report()
        del report["facts"]
        self.assertIn("facts: required", validate_report(report))

    def test_rendered_report_contains_all_confirmed_headings(self):
        text = render_weekly_report(self.valid_report())
        for heading in ("本周一句话结论", "账号核心数据", "本周内容表现排行", "高表现候选样本", "账号定位问题及证据", "继续 / 停止 / 开始", "下周 7 天选题", "事实", "推断", "创意", "数据缺失、风险与置信度"):
            self.assertIn(heading, text)

    def test_rendered_report_includes_patterns_section_content(self):
        report = self.valid_report()
        report["patterns"] = ["教程型标题带来更高收藏"]
        text = render_weekly_report(report)
        self.assertIn("## 模式与规律", text)
        self.assertIn("教程型标题带来更高收藏", text)

    def test_budget_rejects_fourth_call_even_below_credit_cap(self):
        with TemporaryDirectory() as directory:
            ledger = BudgetLedger(Path(directory) / "budget.json")
            for i in range(3):
                ledger.record("xiaohongshu:account:2026-08-17", f"tool-{i}", Decimal("1"), f"t{i}")
            self.assertFalse(ledger.can_spend("xiaohongshu:account:2026-08-17", Decimal("0.1")))

    def test_budget_rejects_credit_overflow(self):
        with TemporaryDirectory() as directory:
            ledger = BudgetLedger(Path(directory) / "budget.json")
            ledger.record("week", "tool", Decimal("4.5"), "now")
            self.assertFalse(ledger.can_spend("week", Decimal("0.6")))

    def test_budget_record_rejects_fourth_call_and_does_not_persist(self):
        with TemporaryDirectory() as directory:
            ledger = BudgetLedger(Path(directory) / "budget.json")
            for i in range(3):
                ledger.record("week", f"tool-{i}", Decimal("1"), f"t{i}")
            with self.assertRaises(BudgetStateError):
                ledger.record("week", "tool-3", Decimal("0.1"), "t3")
            self.assertFalse(ledger.can_spend("week", Decimal("0")))

    def test_budget_record_rejects_credit_overflow_and_does_not_persist(self):
        with TemporaryDirectory() as directory:
            ledger = BudgetLedger(Path(directory) / "budget.json")
            ledger.record("week", "tool", Decimal("4.5"), "now")
            with self.assertRaises(BudgetStateError):
                ledger.record("week", "tool-2", Decimal("0.6"), "later")
            self.assertFalse(ledger.can_spend("week", Decimal("0.6")))

    def test_budget_rejects_malformed_negative_and_non_finite_state(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            path.write_text('{"weeks":{"negative":{"calls":-1,"credits":"0","records":[]}}}')
            with self.assertRaises(BudgetStateError):
                BudgetLedger(path).can_spend("negative", Decimal("0"))
            path.write_text('{"weeks":{"nan":{"calls":0,"credits":"NaN","records":[]}}}')
            with self.assertRaises(BudgetStateError):
                BudgetLedger(path).can_spend("nan", Decimal("0"))
