import os
import subprocess
import tempfile
import unittest
from unittest import mock

import prepare
from tests.support import FolderTest


class ValidateUrlTest(FolderTest):
    def test_accepts_https_from_any_server(self):
        for url in (
            "https://github.com/owner/project",
            "https://gitlab.com/group/subgroup/project.git",
            "https://git.example.com:8443/owner/project",
        ):
            self.assertEqual(prepare.validate_url(url), url)

    def test_drops_query_and_fragment(self):
        self.assertEqual(prepare.validate_url("https://a.com/b/c/?x=1#y"), "https://a.com/b/c")

    def test_refuses_dangerous_addresses(self):
        cases = {
            "http://github.com/a/b": "unsupported_protocol",
            "file:///etc": "unsupported_protocol",
            "ssh://git@github.com/a/b": "unsupported_protocol",
            "git@github.com:a/b": "unsupported_protocol",
            "ext::sh": "unsupported_protocol",
            "https://user:pass@github.com/a/b": "credential_in_url",
            "https://token@github.com/a/b": "credential_in_url",
            "https://github.com/a/b\n--upload-pack=x": "invalid_url",
            "https://-oProxyCommand=x/a": "invalid_url",
            "https://github.com": "invalid_url",
            "https://github.com:port/a": "invalid_url",
            "https://github.com/a/b/tree/main": "page_link",
        }
        for url, code in cases.items():
            with self.subTest(url=url):
                self.assert_refused(code, prepare.validate_url, url)


class DownloadTest(FolderTest):
    """Uses the real clone command against a local repository, with file:// allowed only here."""

    def clone(self, **extra_environment):
        environment = {**prepare.clone_environment(False), "GIT_ALLOW_PROTOCOL": "file", **extra_environment}
        destination = self.root.parent / "copy"
        command = prepare.clone_command(self.root.as_uri(), destination)
        subprocess.run(command, env=environment, check=True, capture_output=True)
        return destination

    def test_runs_no_hook_from_the_persons_template(self):
        self.write("a.txt", "x")
        self.git("init", "--quiet")
        self.commit_all()
        template, proof = self.root.parent / "template", self.root.parent / "hook-ran"
        hook = template / "hooks" / "post-checkout"
        hook.parent.mkdir(parents=True)
        hook.write_text(f'#!/bin/sh\necho x >> "{proof.as_posix()}"\n')
        hook.chmod(0o755)
        control = self.root.parent / "control"
        subprocess.run(
            ["git", "clone", "--quiet", f"--template={template}", str(self.root), str(control)],
            check=True,
            capture_output=True,
        )
        before = proof.read_text()
        self.assertTrue(before, "the control clone should run the hook")

        self.clone(GIT_TEMPLATE_DIR=str(template))
        self.assertEqual(proof.read_text(), before)

    def test_does_not_create_links_to_the_outside(self):
        self.link(self.root / "outside", self.root.parent)
        self.git("init", "--quiet")
        self.commit_all()
        self.assertFalse((self.clone() / "outside").is_symlink())

    def test_the_persons_environment_cannot_allow_other_protocols(self):
        with mock.patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "file:ext"}):
            self.assertEqual(prepare.clone_environment(False)["GIT_ALLOW_PROTOCOL"], "https")

    def test_a_failed_download_leaves_nothing_behind(self):
        broken_command = ["git", "clone", "--", "ext::x", "y"]
        in_test_folder = mock.patch.object(tempfile, "tempdir", str(self.root))
        with in_test_folder, mock.patch.object(prepare, "clone_command", return_value=broken_command):
            self.assert_refused("download_failed", prepare.open_target, "https://example.com/a/b")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_stops_a_download_over_the_limit(self):
        self.write("large.txt", "x" * 5000)
        with mock.patch.object(prepare, "MAX_DOWNLOAD_BYTES", 1000):
            self.assert_refused("too_large", prepare.wait_within_limits, mock.Mock(returncode=None), self.root)


class CloseTest(FolderTest):
    """The system's temporary folder is replaced by one that belongs to the test."""

    def setUp(self):
        super().setUp()
        self.temporary = self.root.parent
        patch = mock.patch.object(tempfile, "tempdir", str(self.temporary))
        patch.start()
        self.addCleanup(patch.stop)

    def test_deletes_its_own_folder(self):
        folder = self.temporary / (prepare.TEMPORARY_PREFIX + "own")
        folder.mkdir()
        (folder / "object").write_text("x")
        (folder / "object").chmod(0o400)
        prepare.close_target(folder)
        self.assertFalse(folder.exists())

    def test_refuses_any_other_folder(self):
        lookalike = self.root / (prepare.TEMPORARY_PREFIX + "x")
        lookalike.mkdir()
        escape = self.temporary / (prepare.TEMPORARY_PREFIX + "x") / ".." / self.root.name
        # Deleting is switched off here, so a mistake in the check could not delete anything.
        with mock.patch.object(prepare, "remove_tree") as remove_tree:
            for folder in (self.root, self.temporary, lookalike, escape):
                with self.subTest(folder=folder):
                    self.assert_refused("not_temporary", prepare.close_target, folder)
        remove_tree.assert_not_called()


class LocalFolderTest(FolderTest):
    def test_uses_the_folder_in_place(self):
        self.assertEqual(prepare.open_target(str(self.root))["path"], str(self.root))

    def test_missing_folder(self):
        self.assert_refused("folder_not_found", prepare.open_target, str(self.root / "missing"))


if __name__ == "__main__":
    unittest.main()
