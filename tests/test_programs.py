import os
import unittest
from pathlib import Path
from unittest import mock

from tests.support import FolderTest
from veteran_audit import git, scanners
from veteran_audit.programs import find_program


class ProgramTest(FolderTest):
    def program(self, folder, name, text="#!/bin/sh\n"):
        path = folder / (name + (".EXE" if os.name == "nt" else ""))
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)
        return path

    def test_never_runs_a_program_that_the_project_brings(self):
        planted, installed = self.program(self.root, "git"), self.program(self.root.parent / "bin", "git")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        relative = os.pathsep.join(["", ".", planted.parent.name])
        with mock.patch.dict(os.environ, {"PATH": relative}):
            self.assertIsNone(find_program("git"))
        with mock.patch.dict(os.environ, {"PATH": os.pathsep.join([relative, str(installed.parent)])}):
            self.assertEqual(Path(find_program("git")), installed)

    @unittest.skipIf(os.name == "nt", "the scanner here is a shell script")
    def test_a_scanner_that_calls_git_runs_no_program_of_the_project(self):
        self.write("app.py", "x\n")
        self.git("init", "--quiet")
        proof = self.root.parent / "ran"
        monitor = self.program(self.root.parent / "tools", "monitor", f'#!/bin/sh\necho x >> "{proof}"\n')
        self.git("config", "core.fsmonitor", str(monitor))
        self.git("status")
        self.assertTrue(proof.exists(), "plain Git should run the program")
        proof.unlink()
        scanner = f'#!/bin/sh\n"{git.program()}" -C "{self.root}" status\nexit 0\n'
        folder = self.program(self.root.parent / "tools", "semgrep", scanner).parent
        with mock.patch.dict(os.environ, {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}):
            scanners.run_scanner("semgrep", self.root, self.root.parent)
        self.assertFalse(proof.exists())


if __name__ == "__main__":
    unittest.main()
