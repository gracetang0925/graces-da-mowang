import unittest
from datetime import date
from decimal import Decimal
import json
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
            "hook": "我以为 Agent 只是聊天机器人。",
            "body": "我以为 Agent 只是聊天机器人。\n真正动手后才发现差别在这里。",
            "cta": "收藏后一起完成第一个 Agent。",
            "tags": ["AI学习", "AI Agent", "文科生", "零基础", "效率工具"],
            "images": [{
                "order": 1,
                "role": "封面",
                "path": "cover.png",
                "rights": "ai_generated",
                "source_url": "",
            }],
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

    def test_post_package_requires_hook_within_first_three_non_empty_body_lines(self):
        missing = self.valid_post_package()
        del missing["hook"]
        self.assertIn("hook: required", validate_post_package(missing))

        late = self.valid_post_package()
        late["body"] = "第一行\n\n第二行\n第三行\n我以为 Agent 只是聊天机器人。"
        self.assertIn("hook: must appear within first three non-empty body lines", validate_post_package(late))

    def test_post_package_requires_positive_contiguous_unique_image_order(self):
        package = self.valid_post_package()
        package["images"] = [
            {"order": 1, "role": "封面", "path": "cover.png", "rights": "ai_generated"},
            {"order": 3, "role": "正文", "path": "body.png", "rights": "original"},
        ]
        self.assertIn("images: order must be unique and contiguous from 1", validate_post_package(package))

        package["images"][1]["order"] = 0
        self.assertIn("images: order must be a positive integer", validate_post_package(package))

    def test_post_package_requires_image_role_and_path(self):
        package = self.valid_post_package()
        package["images"][0]["role"] = ""
        package["images"][0]["path"] = None
        errors = validate_post_package(package)
        self.assertIn("images: role required", errors)
        self.assertIn("images: path required", errors)

    def test_post_package_requires_http_source_url_for_licensed_media(self):
        for source_url in (None, "ftp://example.com/image.png", "https://", "http://["):
            with self.subTest(source_url=source_url):
                package = self.valid_post_package()
                package["images"][0]["rights"] = "open_license"
                package["images"][0]["source_url"] = source_url
                self.assertIn(
                    "images: source_url must be an http(s) URL for licensed media",
                    validate_post_package(package),
                )

    @staticmethod
    def valid_report():
        return {
            "account": "文科生挑战AI世界", "week_start": "2026-08-17", "week_end": "2026-08-23",
            "summary": "本周应聚焦零基础 Agent 实践。", "account_metrics": [], "content_ranking": [],
            "viral_samples": [], "patterns": [], "positioning": [],
            "actions": {"continue": [], "stop": [], "start": []}, "next_week_plan": [], "experiments": [],
            "limitations": ["公开互动数据不完整"], "facts": [], "inferences": [], "creative": [],
            "agentkey": {"calls": 2, "credits": "3.25", "refreshed": False, "observed_at": "2026-08-23T18:00:00+08:00"},
        }

    def test_report_requires_facts_inferences_and_creative_sections(self):
        report = self.valid_report()
        del report["facts"]
        self.assertIn("facts: required", validate_report(report))

    def test_report_rejects_tuesday_to_wednesday_interval(self):
        report = self.valid_report()
        report["week_start"] = "2026-08-18"
        report["week_end"] = "2026-08-19"
        errors = validate_report(report)
        self.assertIn("week_start: must be Monday", errors)
        self.assertIn("week_end: must be Sunday", errors)
        self.assertIn("report week: must span seven inclusive days", errors)

    def test_report_rejects_monday_to_saturday_interval(self):
        report = self.valid_report()
        report["week_end"] = "2026-08-22"
        errors = validate_report(report)
        self.assertNotIn("week_start: must be Monday", errors)
        self.assertIn("week_end: must be Sunday", errors)
        self.assertIn("report week: must span seven inclusive days", errors)

    def test_report_accepts_valid_historical_monday_to_sunday_interval(self):
        report = self.valid_report()
        report["week_start"] = "2025-01-06"
        report["week_end"] = "2025-01-12"
        self.assertEqual(validate_report(report), [])

    def test_report_rejects_malformed_or_over_cap_agentkey_status(self):
        invalid_values = (
            None,
            {"calls": True, "credits": "1", "refreshed": True, "observed_at": "now"},
            {"calls": 4, "credits": "1", "refreshed": True, "observed_at": "now"},
            {"calls": 1, "credits": "NaN", "refreshed": True, "observed_at": "now"},
            {"calls": 1, "credits": "5.01", "refreshed": True, "observed_at": "now"},
            {"calls": 1, "credits": "1", "refreshed": 1, "observed_at": "now"},
            {"calls": 1, "credits": "1", "refreshed": True, "observed_at": ""},
        )
        for agentkey in invalid_values:
            with self.subTest(agentkey=agentkey):
                report = self.valid_report()
                report["agentkey"] = agentkey
                self.assertTrue(any(error.startswith("agentkey:") for error in validate_report(report)))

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

    def test_rendered_report_shows_agentkey_status_and_stale_banner(self):
        text = render_weekly_report(self.valid_report())
        self.assertIn("## 数据新鲜度与 AgentKey 消耗", text)
        self.assertIn("调用次数: 2", text)
        self.assertIn("实际 credits: 3.25", text)
        self.assertIn("刷新状态: 未刷新", text)
        self.assertIn("观察时间: 2026-08-23T18:00:00+08:00", text)
        self.assertIn("**本周高表现样本未刷新**", text)
        self.assertLess(text.index("**本周高表现样本未刷新**"), text.index("## 本周一句话结论"))

    def test_rendered_report_omits_stale_banner_when_agentkey_refreshed(self):
        report = self.valid_report()
        report["agentkey"]["refreshed"] = True
        self.assertNotIn("本周高表现样本未刷新", render_weekly_report(report))

    def test_rendered_evidence_urls_are_markdown_links(self):
        report = self.valid_report()
        report["viral_samples"] = [{"title": "样本", "url": "https://example.com/note"}]
        self.assertIn("证据来源: [原帖](https://example.com/note)", render_weekly_report(report))

    def test_pending_budget_reservation_counts_call_and_estimated_credits(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            ledger = BudgetLedger(path)
            reservation_id = ledger.reserve("week", "search_posts", Decimal("4.5"), "reserved-now")
            self.assertTrue(ledger.can_spend("week", Decimal("0.5")))
            self.assertFalse(ledger.can_spend("week", Decimal("0.6")))
            state = json.loads(path.read_text(encoding="utf-8"))["weeks"]["week"]
            self.assertEqual(state["calls"], 1)
            self.assertEqual(state["credits"], "4.5")
            self.assertEqual(state["records"], [{
                "reservation_id": reservation_id,
                "tool": "search_posts",
                "estimated_credits": "4.5",
                "actual_credits": None,
                "status": "pending",
                "reserved_at": "reserved-now",
                "reconciled_at": None,
            }])

    def test_budget_reservation_rejects_fourth_call_and_estimate_over_cap(self):
        with TemporaryDirectory() as directory:
            ledger = BudgetLedger(Path(directory) / "budget.json")
            for i in range(3):
                ledger.reserve("week", f"tool-{i}", Decimal("1"), f"t{i}")
            with self.assertRaises(BudgetStateError):
                ledger.reserve("week", "tool-3", Decimal("0.1"), "t3")

            fresh = BudgetLedger(Path(directory) / "fresh.json")
            with self.assertRaises(BudgetStateError):
                fresh.reserve("week", "tool", Decimal("5.1"), "now")
            self.assertTrue(fresh.can_spend("week", Decimal("5")))

    def test_budget_reconcile_success_persists_actual_charge_and_terminal_status(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            ledger = BudgetLedger(path)
            reservation_id = ledger.reserve("week", "search_posts", Decimal("1"), "reserved-now")
            ledger.reconcile("week", reservation_id, Decimal("0.75"), "success", "reconciled-now")
            state = json.loads(path.read_text(encoding="utf-8"))["weeks"]["week"]
            self.assertEqual(state["credits"], "0.75")
            self.assertEqual(state["records"][0]["actual_credits"], "0.75")
            self.assertEqual(state["records"][0]["status"], "success")
            self.assertEqual(state["records"][0]["reconciled_at"], "reconciled-now")

    def test_budget_reconcile_charged_failure_consumes_actual_credits(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            ledger = BudgetLedger(path)
            reservation_id = ledger.reserve("week", "search_posts", Decimal("1"), "reserved-now")
            ledger.reconcile("week", reservation_id, Decimal("0.4"), "failure", "reconciled-now")
            record = json.loads(path.read_text(encoding="utf-8"))["weeks"]["week"]["records"][0]
            self.assertEqual((record["status"], record["actual_credits"]), ("failure", "0.4"))
            self.assertTrue(ledger.can_spend("week", Decimal("4.6")))

    def test_budget_reconcile_persists_actual_over_estimate_then_fails_closed(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            ledger = BudgetLedger(path)
            reservation_id = ledger.reserve("week", "search_posts", Decimal("1"), "reserved-now")
            ledger.reconcile("week", reservation_id, Decimal("5.5"), "success", "reconciled-now")
            state = json.loads(path.read_text(encoding="utf-8"))["weeks"]["week"]
            self.assertEqual(state["credits"], "5.5")
            self.assertEqual(state["records"][0]["actual_credits"], "5.5")
            self.assertFalse(ledger.can_spend("week", Decimal("0")))

    def test_budget_reconcile_rejects_unknown_duplicate_and_malformed_reservations_without_reset(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            ledger = BudgetLedger(path)
            reservation_id = ledger.reserve("week", "search_posts", Decimal("1"), "reserved-now")
            before = path.read_text(encoding="utf-8")
            with self.assertRaises(BudgetStateError):
                ledger.reconcile("week", "unknown", Decimal("1"), "success", "later")
            self.assertEqual(path.read_text(encoding="utf-8"), before)

            ledger.reconcile("week", reservation_id, Decimal("1"), "success", "later")
            reconciled = path.read_text(encoding="utf-8")
            with self.assertRaises(BudgetStateError):
                ledger.reconcile("week", reservation_id, Decimal("1"), "success", "again")
            self.assertEqual(path.read_text(encoding="utf-8"), reconciled)

            malformed = json.loads(reconciled)
            malformed["weeks"]["week"]["records"].append(dict(malformed["weeks"]["week"]["records"][0]))
            malformed["weeks"]["week"]["calls"] = 2
            malformed["weeks"]["week"]["credits"] = "2"
            path.write_text(json.dumps(malformed), encoding="utf-8")
            with self.assertRaises(BudgetStateError):
                ledger.can_spend("week", Decimal("0"))

    def test_budget_rejects_malformed_negative_and_non_finite_state(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "budget.json"
            path.write_text('{"weeks":{"negative":{"calls":-1,"credits":"0","records":[]}}}')
            with self.assertRaises(BudgetStateError):
                BudgetLedger(path).can_spend("negative", Decimal("0"))
            path.write_text('{"weeks":{"nan":{"calls":0,"credits":"NaN","records":[]}}}')
            with self.assertRaises(BudgetStateError):
                BudgetLedger(path).can_spend("nan", Decimal("0"))
