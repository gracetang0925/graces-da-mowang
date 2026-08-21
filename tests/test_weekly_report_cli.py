import importlib.util
import json
from pathlib import Path
import os
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills" / "graces-da-mowang" / "scripts" / "weekly_report.py"


def valid_report():
    return {
        "account": "文科生挑战AI世界", "week_start": "2026-08-17", "week_end": "2026-08-23",
        "summary": "本周应聚焦零基础 Agent 实践。", "account_metrics": [], "content_ranking": [],
        "viral_samples": [], "patterns": [], "positioning": [],
        "actions": {"continue": [], "stop": [], "start": []}, "next_week_plan": [], "experiments": [],
        "limitations": ["公开互动数据不完整"], "facts": ["样本数据已核验"], "inferences": [], "creative": [],
        "agentkey": {"calls": 0, "credits": "0", "refreshed": False},
    }


def run_cli(*arguments, env=None):
    command_env = {key: value for key, value in os.environ.items() if key not in {
        "FEISHU_APP_ID", "FEISHU_APP_SECRET", "FEISHU_WEEKLY_REPORT_FOLDER_TOKEN",
    }}
    command_env.update(env or {})
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        cwd=ROOT,
        env=command_env,
        capture_output=True,
        text=True,
        check=False,
    )


def load_cli_module():
    sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("weekly_report_cli", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class WeeklyReportCliTests(unittest.TestCase):
    def test_feishu_preflight_names_missing_variables_without_values(self):
        result = run_cli("feishu-preflight", env={})
        self.assertEqual(result.returncode, 2)
        self.assertIn("FEISHU_APP_ID", result.stderr)
        self.assertNotIn("secret", result.stderr.lower())

    def test_render_writes_validated_markdown(self):
        with TemporaryDirectory() as directory:
            fixture_path = Path(directory) / "report.json"
            output_path = Path(directory) / "report.md"
            fixture_path.write_text(json.dumps(valid_report(), ensure_ascii=False), encoding="utf-8")
            result = run_cli("render", "--input", str(fixture_path), "--output", str(output_path))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("## 事实", output_path.read_text(encoding="utf-8"))

    def test_feishu_upsert_backs_up_complete_markdown_before_first_remote_write_and_limits_status_fields(self):
        class FakeClient:
            def __init__(self, backup_path):
                self.backup_path = backup_path

            def upsert_markdown(self, folder_token, title, markdown):
                self.assert_backup_precedes_remote_write()
                self.folder_token = folder_token
                self.title = title
                self.markdown = markdown
                return type("Result", (), {"action": "created", "document_id": "doc-123"})()

            def assert_backup_precedes_remote_write(self):
                assert self.backup_path.exists(), "backup must exist before first remote write"
                assert self.backup_path.read_text(encoding="utf-8") == self.expected_markdown

        with TemporaryDirectory() as directory:
            temp_path = Path(directory)
            input_path = temp_path / "report.json"
            backup_dir = temp_path / "backups"
            input_path.write_text(json.dumps(valid_report(), ensure_ascii=False), encoding="utf-8")
            module = load_cli_module()
            expected_markdown = module.render_weekly_report(valid_report())
            expected_backup = backup_dir / "weekly-report-2026-08-17_2026-08-23.md"
            fake_client = FakeClient(expected_backup)
            fake_client.expected_markdown = expected_markdown
            stdout = []
            exit_code = module.main(
                ["feishu-upsert", "--input", str(input_path), "--backup-dir", str(backup_dir)],
                env={"FEISHU_APP_ID": "id", "FEISHU_APP_SECRET": "value", "FEISHU_WEEKLY_REPORT_FOLDER_TOKEN": "folder"},
                client_factory=lambda app_id, app_secret: fake_client,
                stdout=stdout.append,
            )
            self.assertEqual(exit_code, 0)
            status = json.loads(stdout[0])
            self.assertEqual(set(status), {"action", "document_id", "title", "backup_path", "verified"})
            self.assertEqual(status["action"], "created")
            self.assertEqual(status["backup_path"], str(expected_backup))
            self.assertTrue(status["verified"])

    def test_malformed_feishu_response_is_a_generic_remote_failure(self):
        class MalformedResponse:
            status = 200

            def read(self):
                return b"this is not JSON"

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

        module = load_cli_module()
        stderr = []
        with patch("feishu_docs.urlopen", return_value=MalformedResponse()):
            exit_code = module.main(
                ["feishu-preflight"],
                env={
                    "FEISHU_APP_ID": "app-id",
                    "FEISHU_APP_SECRET": "never-print-this-value",
                    "FEISHU_WEEKLY_REPORT_FOLDER_TOKEN": "folder-token",
                },
                client_factory=lambda app_id, app_secret: module.FeishuDocsClient(
                    app_id, app_secret, transport=module.UrllibTransport(), sleep=lambda _: None
                ),
                stderr=stderr.append,
            )
        self.assertEqual(exit_code, 1)
        self.assertEqual(stderr, ["remote Feishu operation failed"])
        self.assertNotIn("never-print-this-value", "\n".join(stderr))


if __name__ == "__main__":
    unittest.main()
