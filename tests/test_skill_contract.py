from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
SKILL_ROOT = ROOT / "skills" / "graces-da-mowang"


class SkillContractTests(unittest.TestCase):
    def test_root_skill_routes_to_all_mandatory_operating_references(self):
        root_skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        for reference in (
            "references/viral-analysis.md",
            "references/xiaohongshu-quality-gate.md",
            "references/feishu-weekly-report.md",
        ):
            self.assertIn(f"]({reference})", root_skill)

    def test_growth_contract_has_three_explicit_ordered_output_slots(self):
        contract = (SKILL_ROOT / "references" / "viral-analysis.md").read_text(encoding="utf-8")
        slots = ("1. **Facts**", "2. **Inferences**", "3. **Creative**")
        positions = [contract.index(slot) for slot in slots]
        self.assertEqual(positions, sorted(positions))

    def test_publish_contract_has_all_approved_preclick_and_postpublish_readback_fields(self):
        contract = (SKILL_ROOT / "references" / "xiaohongshu-quality-gate.md").read_text(encoding="utf-8")
        required_lines = (
            "## State 1: Approved package",
            "exact title, full body, exact ordered tags, ordered image list and count, CTA, and rights",
            "## State 2: Pre-click comparison",
            "page title, full body, tags, and image count and order",
            "## State 3: Post-publish read-only verification",
            "URL or ID, visible title, full body, tags, image count and order, account, and timestamp",
        )
        for line in required_lines:
            self.assertIn(line, contract)

    def test_feishu_contract_reserves_before_agentkey_and_reconciles_every_billed_outcome(self):
        contract = (SKILL_ROOT / "references" / "feishu-weekly-report.md").read_text(encoding="utf-8")
        ordered_steps = ("budget-reserve", "AgentKey `execute_tool`", "budget-reconcile")
        positions = [contract.index(step) for step in ordered_steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("every billed success or failure", contract)
        self.assertIn("Failed calls count", contract)


if __name__ == "__main__":
    unittest.main()
