import subprocess
import unittest
from unittest import mock

from tests.support import FAKE_GITHUB_TOKEN, FolderTest
from veteran_audit import report


class ProtectTest(FolderTest):
    def setUp(self):
        super().setUp()
        self.git("init", "--quiet")
        self.report = self.root.parent / "report.md"
        self.report.write_text("# Report\n", encoding="utf-8")

    def save(self, **options):
        return report.save(self.root, self.report, **options)

    def assert_invisible_to_git(self):
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), "")
        self.git("add", "--all")
        self.assertEqual(self.git("ls-files"), "")

    def test_creates_a_folder_only_with_consent(self):
        self.assertTrue(report.where(self.root)["needs_consent"])
        self.assert_refused("needs_consent", self.save)
        self.assertEqual([path.name for path in self.root.iterdir()], [".git"])
        self.save(create=True)
        self.assertTrue((self.root / ".docs/SCRATCHPAD.md").exists())
        self.assert_invisible_to_git()

    def test_uses_an_ignored_folder_without_asking(self):
        self.write(".gitignore", ".notes/\n")
        (self.root / ".notes").mkdir()
        self.commit_all()
        self.save()
        self.assertTrue((self.root / ".notes/SCRATCHPAD.md").exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_avoids_a_versioned_folder(self):
        self.write(".docs/guide.md", "x")
        self.commit_all()
        self.assertEqual(report.where(self.root)["folder"], ".veteran-audit")
        self.save(create=True)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), "")
        self.assertFalse(report.where(self.root)["needs_consent"], "the second audit uses the same folder")

    def test_a_similar_path_does_not_count_as_a_mention(self):
        finding = {"file": "a.py", "line": 5, "title": "t"}
        for text, is_cited in (("`a.py:5`", True), ("data.py:5", False), ("src/a.py:5", False), ("a.py:50", False)):
            with self.subTest(text=text):
                self.assertEqual(report.is_cited(finding, text), is_cited)

    def test_avoids_a_report_that_git_already_tracks(self):
        self.write(".docs/SCRATCHPAD.md", "mine")
        self.commit_all()
        self.write(".gitignore", ".docs/\n")
        self.save(create=True)
        self.assertEqual((self.root / ".docs/SCRATCHPAD.md").read_text(), "mine")

    def test_never_follows_a_link_to_another_folder(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        self.write(".gitignore", ".docs\n")
        self.link(self.root / ".docs", outside)
        self.save(create=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_a_subfolder_uses_the_root_of_the_repository(self):
        self.write("api/app.py", "x")
        report.save(self.root / "api", self.report, create=True)
        self.assertTrue((self.root / ".docs/SCRATCHPAD.md").exists())

    def test_keeps_what_the_person_wrote(self):
        self.save(create=True)
        path = self.root / ".docs/SCRATCHPAD.md"
        path.write_bytes("minhas anotações  \r\n".encode() + path.read_bytes() + b"after\n")
        self.report.write_text("# Second\n", encoding="utf-8")
        self.assertTrue(self.save()["updated"])
        text = path.read_bytes().decode()
        self.assertTrue(text.startswith("minhas anotações  \r\n"))
        self.assertTrue(text.endswith("after\n"))
        self.assertIn("# Second", text)
        self.assertNotIn("# Report", text)

    def test_adds_its_section_to_an_existing_file(self):
        self.write(".gitignore", ".docs/\n")
        self.write(".docs/SCRATCHPAD.md", "mine\n")
        self.save()
        self.assertTrue((self.root / ".docs/SCRATCHPAD.md").read_text().startswith("mine\n\n" + report.START))

    def test_refuses_to_guess_when_the_markers_are_broken(self):
        self.write(".gitignore", ".docs/\n")
        for text in (report.START, report.END + report.START, report.START * 2 + report.END):
            path = self.write(".docs/SCRATCHPAD.md", text)
            self.assert_refused("broken_markers", self.save)
            self.assertEqual(path.read_text(), text)

    def test_leaves_a_file_in_another_encoding_untouched(self):
        self.write(".gitignore", ".docs/\n")
        path = self.write(".docs/SCRATCHPAD.md", "")
        path.write_bytes(b"\xff\xfeanota\xe7\xe3o")
        self.assert_refused("not_utf8", self.save)
        self.assertEqual(path.read_bytes(), b"\xff\xfeanota\xe7\xe3o")

    def test_a_failed_write_keeps_the_previous_report(self):
        self.save(create=True)
        path = self.root / ".docs/SCRATCHPAD.md"
        before = path.read_bytes()
        with mock.patch.object(report.os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            self.save()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sorted(item.name for item in path.parent.iterdir()), [".gitignore", "SCRATCHPAD.md"])

    def test_masks_secrets_before_saving(self):
        self.report.write_text(f"token {FAKE_GITHUB_TOKEN}", encoding="utf-8")
        self.save(create=True)
        self.assertNotIn(FAKE_GITHUB_TOKEN, (self.root / ".docs/SCRATCHPAD.md").read_text())

    def test_text_from_the_project_does_nothing_in_the_report(self):
        self.report.write_text("![](https://a.example/x) <!-- hidden `<b>` and a < b", encoding="utf-8")
        self.save(create=True)
        text = (self.root / ".docs/SCRATCHPAD.md").read_text()
        self.assertIn("!\\[](https://a.example/x) &lt;!-- hidden `<b>` and a < b", text)

    def test_warns_about_text_that_is_not_ours(self):
        self.assertFalse(self.save(create=True)["has_other_text"])
        path = self.root / ".docs/SCRATCHPAD.md"
        path.write_text("Nothing was found.\n" + path.read_text())
        self.assertTrue(self.save()["has_other_text"])

    def test_a_secret_shaped_text_cannot_hide_the_findings_after_it(self):
        self.report.write_text("-----BEGIN " + "PRIVATE KEY-----\n`a.py:5`", encoding="utf-8")
        finding = {"file": "a.py", "line": 5, "title": "t"}
        self.assert_refused("report_incomplete", report.require_findings, self.report, [finding])

    def test_avoids_a_folder_with_the_same_name_in_other_case(self):
        self.write(".gitignore", ".docs/\n")
        self.write(".docs/scratchpad.md", "versioned")
        self.assertEqual(report.where(self.root)["folder"], ".veteran-audit")

    def test_the_projects_settings_cannot_move_the_report(self):
        other = self.root.parent / "other"
        other.mkdir()
        self.git("config", "core.worktree", str(other))
        self.assert_refused("git_refused", self.save, create=True)
        self.assertEqual(list(other.iterdir()), [])

    def test_the_repository_name_cannot_leave_the_folder(self):
        result = self.save(name="../../github.com/owner/project", create=True)
        self.assertTrue(result["report"].startswith(str(self.root / ".docs")))
        self.assert_refused("invalid_name", self.save, name="../..")

    def test_a_repository_that_git_refuses_is_not_treated_as_unversioned(self):
        refusal = subprocess.CompletedProcess([], 128, b"", b"fatal: detected dubious ownership in repository")
        with mock.patch("veteran_audit.git.run_git", return_value=refusal):
            self.assert_refused("git_refused", self.save, create=True)


class WithoutGitTest(FolderTest):
    def test_the_new_folder_is_born_protected(self):
        draft = self.root.parent / "report.md"
        draft.write_text("# Report\n", encoding="utf-8")
        report.save(self.root, draft, create=True)
        self.assertEqual((self.root / ".docs/.gitignore").read_text(), "*\n")
        self.assertFalse(report.where(self.root)["needs_consent"])


if __name__ == "__main__":
    unittest.main()
