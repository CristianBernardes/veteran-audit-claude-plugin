import unittest
from unittest import mock

from tests.support import FolderTest
from veteran_audit import inventory
from veteran_audit.tools import tool_status


class InventoryTest(FolderTest):
    def paths(self, result):
        return [item["path"] for item in result["sources"]]

    def test_counts_only_the_projects_own_source(self):
        self.write("src/app.py", "a\nb\nc")
        self.write("node_modules/x/index.js", "x\n")
        self.write("web/app.min.js", "x\n")
        self.write("ignored.py", "x\n")
        self.write(".gitignore", "ignored.py\n")
        self.git("init", "--quiet")
        result = inventory.inspect(self.root)
        self.assertEqual(result["languages"], {"Python": {"files": 1, "lines": 3}})
        self.assertEqual(result["skipped"], {"third_party": 1, "generated": 1})

    def test_old_and_unknown_languages_count_as_code(self):
        self.write("PAYROLL.CBL", "       MOVE A TO B.\n")
        self.write("MAINFRAME/PAY001", "       IDENTIFICATION DIVISION.\n")
        self.write("MAINFRAME/NIGHTLY", "//NIGHTLY JOB (ACCT),'PAY'\n")
        self.write("tool", "#!/usr/bin/env python3\n")
        self.write("app.brandnew", "let there be code\n")
        languages = inventory.inspect(self.root)["languages"]
        self.assertEqual(set(languages), {"COBOL", "JCL", "Script (python)", "Other (.brandnew)"})
        self.assertEqual(languages["COBOL"]["files"], 2)

    def test_documents_data_and_images_are_not_code(self):
        self.write("app.py", "x\n")
        names = ["LICENSE", "LICENSE.APACHE", "README.md", "data.csv", "a.yaml", "Dockerfile.prod", ".env", "tool.1"]
        for name in names:
            self.write(name, "x\n")
        self.write("logo.weird", "\0\0")
        self.write("empty.ico", "")
        result = inventory.inspect(self.root)
        self.assertEqual(self.paths(result), ["app.py"])
        self.assertEqual(result["skipped"], {})

    def test_works_without_git(self):
        self.write("main.go", "package main\n")
        self.write("vendor/x/x.go", "package x\n")
        result = inventory.inspect(self.root)
        self.assertFalse(result["versioned"])
        self.assertEqual(self.paths(result), ["main.go"])

    def test_never_follows_a_link_out_of_the_project(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "secret.py").write_text("x\n")
        self.write("app.py", "x\n")
        self.link(self.root / "linked.py", outside / "secret.py")
        self.link(self.root / "linked", outside)
        for versioned in (False, True):
            if versioned:
                self.git("init", "--quiet")
            with self.subTest(versioned=versioned):
                self.assertEqual(self.paths(inventory.inspect(self.root)), ["app.py"])

    def test_a_subfolder_is_described_on_its_own(self):
        self.git("init", "--quiet")
        self.write("api/a.py", "x\n")
        self.write("web/b.js", "x\n")
        self.commit_all()
        result = inventory.inspect(self.root / "api")
        self.assertEqual(self.paths(result), ["a.py"])
        self.assertEqual(result["sources"][0]["changes"], 1)

    def test_names_with_spaces_and_accents(self):
        self.git("init", "--quiet")
        self.write("src/ação de venda.py", "x\n")
        self.commit_all()
        self.assertEqual(self.paths(inventory.inspect(self.root)), ["src/ação de venda.py"])

    def test_runs_no_program_set_by_the_project(self):
        self.write("app.py", "x\n")
        self.git("init", "--quiet")
        proof = self.root.parent / "ran"
        script = self.root.parent / "monitor.sh"
        script.write_text(f'#!/bin/sh\necho x >> "{proof.as_posix()}"\n')
        script.chmod(0o755)
        self.git("config", "core.fsmonitor", script.as_posix())
        self.git("status")
        self.assertTrue(proof.exists(), "plain Git should run the program")
        before = proof.read_text()
        inventory.inspect(self.root)
        self.assertEqual(proof.read_text(), before)

    def test_folder_without_code(self):
        self.write("notes.txt", "x")
        self.assert_refused("no_source_code", inventory.inspect, self.root)

    def test_suggests_how_to_install_only_what_is_missing(self):
        with mock.patch("veteran_audit.tools.shutil.which", lambda name: "/x" if name == "trivy" else None):
            tools = {tool["name"]: tool for tool in tool_status("Windows")}
        self.assertNotIn("install", tools["trivy"])
        self.assertEqual(tools["gitleaks"]["install"], "winget install Gitleaks.Gitleaks")


if __name__ == "__main__":
    unittest.main()
