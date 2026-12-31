import tempfile
import unittest
from unittest import mock

import guard
from tests.support import FolderTest
from veteran_audit import workspace


class GuardTest(FolderTest):
    def setUp(self):
        super().setUp()
        self.outside = self.root.parent
        temporary = self.outside / "temporary"
        temporary.mkdir()
        patch = mock.patch.object(tempfile, "tempdir", str(temporary))
        patch.start()
        self.addCleanup(patch.stop)
        self.write("src/app.py", "x")
        self.write("src/leak.py", "x")
        (self.outside / "private.key").write_text("x")

    def open_audit(self):
        run = workspace.create()
        workspace.write_json(run / workspace.STATE, {"project": str(self.root)})
        workspace.write_json(run / "plan.json", {"coverage": {"files_with_secrets_not_read": ["src/leak.py"]}})
        return run

    def judge(self, tool="Read", **arguments):
        event = {"tool_name": tool, "cwd": str(self.root), "tool_input": arguments}
        judgement = guard.judge_write(event) if tool == "Write" else guard.judge_read(event)
        return judgement and judgement[0]

    def test_the_project_and_the_instructions_are_free(self):
        run = self.open_audit()
        instructions = [run / "assignments/code.md", run / "assignments/verifier.md"]
        for path in ("src/app.py", self.root / "src/app.py", *instructions):
            self.assertEqual(self.judge(file_path=str(path)), "allow")
        self.assertEqual(self.judge("Grep", pattern="password"), "allow")
        self.assertEqual(self.judge("Glob", pattern="**/*.py"), "allow")

    def test_everything_else_is_closed(self):
        run = self.open_audit()
        for path in ("../private.key", "src/../../private.key", self.outside / "private.key", run / "state.json"):
            with self.subTest(path=path):
                self.assertEqual(self.judge(file_path=str(path)), "deny")
        self.assertEqual(self.judge("Grep", pattern="x", path=str(self.outside)), "deny")
        for pattern in ("../*.key", "*/../../*.key", "{/etc,src}/*", "{src,../..}/*"):
            with self.subTest(pattern=pattern):
                self.assertEqual(self.judge("Glob", pattern=pattern), "deny")
        self.assertEqual(self.judge("Glob", pattern="src/{app,leak}.py"), "allow")
        self.assertEqual(self.judge("Glob", pattern=f"{self.outside.as_posix()}/*.key"), "deny")

    def test_a_link_does_not_open_a_way_out(self):
        self.open_audit()
        self.link(self.root / "link.txt", self.outside / "private.key")
        self.assertEqual(self.judge(file_path="link.txt"), "deny")

    def test_a_file_with_a_secret_is_closed(self):
        self.open_audit()
        self.assertEqual(self.judge(file_path="src/leak.py"), "deny")
        for path in ("", "src", "src/leak.py"):
            with self.subTest(path=path):
                self.assertEqual(self.judge("Grep", pattern="key", path=path, output_mode="content"), "deny")
                self.assertEqual(self.judge("Grep", pattern="key", path=path), "allow")
        self.assertEqual(self.judge("Grep", pattern="x", path="src/app.py", output_mode="content"), "allow")

    def test_an_interrupted_audit_does_not_open_a_secret(self):
        runs = [self.open_audit(), self.open_audit()]
        for forgotten in runs:
            with self.subTest(forgotten=forgotten):
                plan = forgotten / workspace.PLAN
                kept = plan.read_text()
                workspace.write_json(plan, {"coverage": {"files_with_secrets_not_read": []}})
                self.assertEqual(self.judge(file_path="src/leak.py"), "deny")
                plan.write_text(kept)

    def test_records_only_what_was_read(self):
        run = self.open_audit()
        self.judge(file_path="src/app.py")
        self.judge(file_path="src/leak.py")
        self.judge("Grep", pattern="x", path="src/app.py")
        self.assertEqual((run / workspace.READ_LOG).read_text(), "src/app.py\n")

    def test_only_the_draft_can_be_written_without_a_question(self):
        run = self.open_audit()
        self.assertEqual(self.judge("Write", file_path=str(run / "report.md")), "allow")
        for path in (run / "state.json", self.root / "report.md"):
            self.assertIsNone(self.judge("Write", file_path=str(path)))

    def test_without_an_audit_the_persons_settings_decide(self):
        self.assertIsNone(self.judge(file_path="src/app.py"))
        self.assertIsNone(self.judge("Write", file_path="report.md"))


if __name__ == "__main__":
    unittest.main()
