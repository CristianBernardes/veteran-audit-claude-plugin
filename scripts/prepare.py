#!/usr/bin/env python3
"""Validate the audit target and, for a URL, download it without running anything from it.

prepare.py open <folder or https URL> [--use-my-git]
prepare.py close <temporary folder>
"""

import argparse
import contextlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from common.cli import AuditError, existing_folder, run
from common.git import clean_environment, current_commit, decode

TEMPORARY_PREFIX = "veteran-audit-"
MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
MAX_DOWNLOAD_SECONDS = 300
PAGE_MARKERS = ("/tree/", "/blob/", "/commit/", "/pull/", "/-/", "/src/branch/", "/src/commit/")


def looks_remote(target):
    is_scp_address = re.match(r"^[\w.-]+@[\w.-]+:", target)
    return "://" in target or "::" in target or bool(is_scp_address)


def validate_url(url):
    """Return the address to download, or raise with the reason for the refusal."""
    if re.search(r"[\s\x00-\x1f\x7f\\]", url):
        raise AuditError("invalid_url", "The address has spaces or control characters.")
    try:
        parts = urlsplit(url)
        _ = parts.port  # Reading it is what validates the port.
    except ValueError as error:
        raise AuditError("invalid_url", f"The address is malformed: {error}.") from None
    if parts.scheme != "https":
        raise AuditError("unsupported_protocol", "Only https:// addresses are accepted.")
    if "@" in parts.netloc:
        raise AuditError("credential_in_url", "Remove the user or password from the address.")
    if not parts.hostname or parts.hostname.startswith("-") or not parts.path.strip("/"):
        raise AuditError("invalid_url", "The address does not point to a repository.")
    if any(marker in parts.path + "/" for marker in PAGE_MARKERS):
        raise AuditError("page_link", "This is the link of a page. Use the address of the repository.")
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


def clone_environment(use_my_git):
    environment = clean_environment()
    environment["GIT_LFS_SKIP_SMUDGE"] = "1"
    if use_my_git:
        # A private repository needs the person's credential, and many people rewrite https to ssh.
        environment["GIT_ALLOW_PROTOCOL"] = "https:ssh"
        environment["GIT_SSH_COMMAND"] = "ssh -oBatchMode=yes"
    else:
        environment.update(
            GIT_ALLOW_PROTOCOL="https",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_ASKPASS="",
            SSH_ASKPASS="",
        )
    return environment


def clone_command(url, destination):
    return [
        "git",
        "-c", "core.hooksPath=" + os.devnull,
        "clone", "--quiet", "--template=", "--depth", "1", "--single-branch", "--no-tags",
        "--no-recurse-submodules",
        "--config", "core.symlinks=false",
        "--config", "core.hooksPath=" + os.devnull,
        "--", url, str(destination),
    ]  # fmt: skip


def folder_size(folder):
    total = 0
    for parent, _, names in os.walk(folder):
        for name in names:
            try:
                total += os.lstat(os.path.join(parent, name)).st_size
            except FileNotFoundError:
                continue  # Git renames its temporary files while it downloads.
    return total


def wait_within_limits(process, folder):
    deadline = time.monotonic() + MAX_DOWNLOAD_SECONDS
    while True:
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(timeout=0.5)
        if folder_size(folder) > MAX_DOWNLOAD_BYTES:
            raise AuditError("too_large", f"The repository is over {MAX_DOWNLOAD_BYTES // 1024**2} MB.")
        if process.returncode is not None:
            return
        if time.monotonic() > deadline:
            raise AuditError("download_timeout", f"The download took over {MAX_DOWNLOAD_SECONDS} seconds.")


def download(url, destination, use_my_git):
    with tempfile.TemporaryFile() as messages:
        try:
            process = subprocess.Popen(
                clone_command(url, destination),
                env=clone_environment(use_my_git),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=messages,
            )
        except FileNotFoundError:
            raise AuditError("git_missing", "Git is not installed or is not on the PATH.") from None
        try:
            wait_within_limits(process, destination.parent)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode != 0:
            messages.seek(0)
            raise AuditError("download_failed", decode(messages.read()).strip()[-500:])


def open_target(target, use_my_git=False):
    if not looks_remote(target):
        return {"path": str(existing_folder(target)), "temporary": None, "source": "folder"}

    url = validate_url(target)
    temporary = Path(tempfile.mkdtemp(prefix=TEMPORARY_PREFIX))
    try:
        repository = temporary / "repository"
        download(url, repository, use_my_git)
        commit = current_commit(repository)
        if commit is None:
            raise AuditError("empty_repository", "The repository has no commits.")
    except BaseException:
        close_target(temporary)
        raise
    return {"path": str(repository), "temporary": str(temporary), "source": url, "commit": commit}


def close_target(folder):
    """Delete a folder created by `open_target`, and refuse any other."""
    folder = Path(folder)
    is_ours = (
        folder.name.startswith(TEMPORARY_PREFIX)
        and not folder.is_symlink()
        and folder.parent.resolve() == Path(tempfile.gettempdir()).resolve()
    )
    if not is_ours:
        raise AuditError("not_temporary", "This folder was not created by Veteran Audit.")
    if folder.exists():
        remove_tree(folder)
    return {"closed": str(folder)}


def remove_tree(folder):
    def make_writable_and_retry(function, path, _):
        # Git marks its objects as read-only, and Windows does not delete those.
        os.chmod(path, stat.S_IWRITE)
        function(path)

    handler = "onexc" if sys.version_info >= (3, 12) else "onerror"
    shutil.rmtree(folder, **{handler: make_writable_and_retry})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    opening = commands.add_parser("open")
    opening.add_argument("target")
    opening.add_argument("--use-my-git", action="store_true", help="use your Git settings and credential")
    closing = commands.add_parser("close")
    closing.add_argument("folder")
    arguments = parser.parse_args()
    if arguments.command == "open":
        return open_target(arguments.target, arguments.use_my_git)
    return close_target(arguments.folder)


if __name__ == "__main__":
    run(main)
