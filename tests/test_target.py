import errno
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.support import FolderTest
from veteran_audit import target
from veteran_audit.errors import AuditError


class ValidateUrlTest(FolderTest):
    def test_accepts_https_from_any_server(self):
        for url in (
            "https://github.com/owner/project",
            "https://gitlab.com/group/subgroup/project.git",
            "https://git.example.com:8443/owner/project",
        ):
            self.assertEqual(target.validate_url(url), url)

    def test_drops_query_and_fragment(self):
        self.assertEqual(target.validate_url("https://a.com/b/c/?x=1#y"), "https://a.com/b/c")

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
                self.assert_refused(code, target.validate_url, url)


class ReportNameTest(FolderTest):
    def test_names_the_folder_after_the_repository(self):
        self.assertEqual(target.report_name("https://github.com/owner/project.git"), "github.com__owner__project")
        self.assertEqual(target.report_name("https://github.com/owner/project.git/"), "github.com__owner__project")

    def test_two_projects_never_share_a_report(self):
        names = {target.report_name(f"https://a.com/{path}") for path in ("acme/web-api", "acme-web/api")}
        self.assertEqual(len(names), 2)


class DownloadTest(FolderTest):
    """Uses the real clone command against a local repository, with file:// allowed only here."""

    def clone(self, **extra_environment):
        environment = {**target.clone_environment(False), "GIT_ALLOW_PROTOCOL": "file", **extra_environment}
        destination = self.root.parent / "copy"
        command = target.clone_command(self.root.as_uri(), destination)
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
            self.assertEqual(target.clone_environment(False)["GIT_ALLOW_PROTOCOL"], "https")

    def test_stops_a_download_over_the_limit(self):
        self.write("large.txt", "x" * 5000)
        with mock.patch.object(target, "MAX_DOWNLOAD_BYTES", 1000):
            self.assert_refused("too_large", target.wait_within_limits, mock.Mock(returncode=None), self.root)

    def test_empty_files_and_folders_too_deep_also_count(self):
        for number in range(5):
            self.write(f"{number}.txt", "")
        self.assertGreaterEqual(target.folder_size(self.root), 5 * target.BYTES_PER_ENTRY)
        too_deep = OSError(errno.ENAMETOOLONG, "too long")
        with mock.patch.object(target.os, "lstat", side_effect=too_deep):
            self.assert_refused("too_large", target.folder_size, self.root)

    @unittest.skipUnless(hasattr(os, "killpg"), "needs groups of processes")
    def test_a_stopped_download_leaves_no_child_working(self):
        proof = self.root / "alive"
        child = f"import time; time.sleep(1); open({str(proof)!r}, 'w')"
        parent = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(60)"
        process = subprocess.Popen([sys.executable, "-c", parent], start_new_session=True)
        time.sleep(0.5)
        target.stop(process)
        time.sleep(1.2)
        self.assertFalse(proof.exists())

    def test_the_first_attempt_finds_no_saved_password(self):
        self.assertEqual(target.clone_environment(False)["HOME"], os.devnull)
        self.assertNotEqual(target.clone_environment(True).get("HOME"), os.devnull)

    def test_a_download_over_the_time_limit_is_stopped(self):
        sleeping = [sys.executable, "-c", "import time; time.sleep(60)"]
        processes = []
        start = subprocess.Popen

        def remember(*arguments, **options):
            processes.append(start(*arguments, **options))
            return processes[-1]

        with (
            mock.patch.object(target, "MAX_DOWNLOAD_SECONDS", 0),
            mock.patch.object(target, "clone_command", return_value=sleeping),
            mock.patch.object(target.subprocess, "Popen", side_effect=remember),
        ):
            self.assert_refused("download_timeout", target.download, "https://a.com/b", self.root / "copy", False)
        self.assertIsNotNone(processes[0].returncode, "the process must not stay behind")

    def test_a_failed_download_says_why(self):
        failing = [sys.executable, "-c", "import sys; sys.exit('no such repository')"]
        with mock.patch.object(target, "clone_command", return_value=failing), self.assertRaises(AuditError) as caught:
            target.download("https://a.com/b", self.root / "copy", False)
        self.assertEqual((caught.exception.code, str(caught.exception)), ("download_failed", "no such repository"))


if __name__ == "__main__":
    unittest.main()
