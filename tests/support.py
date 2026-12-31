"""Real folders and repositories for the tests. Nothing here uses the network."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from veteran_audit.errors import AuditError

# Built in pieces so that secret scanners do not mistake the tests for a leak.
FAKE_GITHUB_TOKEN = "ghp_" + "a1B2" * 9
FAKE_AWS_KEY = "AKIA" + "ABCDEFGH" * 2


class FolderTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "project"
        self.root.mkdir()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def git(self, *arguments):
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
        result = subprocess.run(
            ["git", *identity, "-c", "core.hooksPath=" + os.devnull, "-C", str(self.root), *arguments],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout

    def commit_all(self):
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "test")

    def assert_refused(self, code, function, *arguments, **options):
        with self.assertRaises(AuditError) as caught:
            function(*arguments, **options)
        self.assertEqual(caught.exception.code, code)

    def link(self, path, destination):
        try:
            path.symlink_to(destination)
        except OSError:
            self.skipTest("this system does not allow links")
