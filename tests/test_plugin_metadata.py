import json
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
MANIFEST_PATH = ROOT / ".codex-plugin" / "plugin.json"


class PluginMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_manifest_exposes_read_and_scoped_write_capabilities(self):
        capabilities = self.manifest["interface"]["capabilities"]
        self.assertIn("Read", capabilities)
        self.assertIn("Write", capabilities)

    def test_default_prompts_are_short_and_limited(self):
        prompts = self.manifest["interface"]["defaultPrompt"]
        self.assertLessEqual(len(prompts), 3)
        self.assertTrue(all(len(prompt) <= 128 for prompt in prompts))

    def test_manifest_references_existing_components(self):
        skills_path = ROOT / self.manifest["skills"]
        self.assertTrue(skills_path.is_dir(), skills_path)
        for server in self.manifest["mcpServers"].values():
            self.assertIn(server["type"], {"http", "stdio", "sse"})
            if server["type"] == "stdio":
                self.assertTrue((ROOT / server["command"]).exists(), server["command"])

    def test_public_docs_describe_feishu_safety_and_budget(self):
        for path in (ROOT / "README.md", ROOT / "docs" / "README_zh.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("FEISHU_WEEKLY_REPORT_FOLDER_TOKEN", text)
            self.assertIn("5 credits", text)
            self.assertRegex(text.lower(), r"publish(?:ing)? readback")


if __name__ == "__main__":
    unittest.main()
