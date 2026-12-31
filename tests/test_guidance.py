import unittest

from tests.support import FolderTest
from veteran_audit import guidance, workspace
from veteran_audit.adapters import detect


class GuidanceTest(FolderTest):
    """The order an agent without our plugin receives, one step at a time."""

    def setUp(self):
        super().setUp()
        for name in ("assignments", "findings"):
            (self.root / name).mkdir()
        for name in ("code", "security", "verifier"):
            (self.root / "assignments" / f"{name}.md").touch()
        workspace.write_json(self.root / "plan.json", {"assignments": [{"name": "code"}, {"name": "security"}]})
        self.use("any")

    def use(self, adapter):
        workspace.write_json(self.root / workspace.STATE, {"adapter": adapter})

    def answer(self, name):
        self.write(name, "{}")

    def test_leads_through_every_assignment(self):
        self.assertIn("code.md", guidance.next_step(self.root, "scan"))
        self.answer("findings/code.json")
        self.assertIn("security.md", guidance.next_step(self.root, "check"))
        self.answer("findings/security.json")
        self.assertIn(" merge ", guidance.next_step(self.root, "check"))
        self.answer("merged.json")
        self.assertIn("verifier.md", guidance.next_step(self.root, "merge", to_verify=2))
        self.assertIn(" finish ", guidance.next_step(self.root, "merge", to_verify=0))
        self.answer("verdict.json")
        self.assertIn(" finish ", guidance.next_step(self.root, "check"))
        self.assertIn(" save ", guidance.next_step(self.root, "finish"))

    def test_only_the_real_plugin_folder_selects_claude_code(self):
        self.write("hooks/hooks.json", "{}")
        self.assertEqual(detect(str(self.root)), "claude-code")
        for guess in ("", "${CLAUDE_PLUGIN_ROOT}", "claude-code", str(self.root / "hooks")):
            self.assertEqual(detect(guess), "any")

    def test_the_plugin_already_knows_the_way(self):
        self.use("claude-code")
        self.assertIsNone(guidance.next_step(self.root, "scan"))


if __name__ == "__main__":
    unittest.main()
