"""Validates the audit target and downloads it, when it is a URL, without running anything from it."""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from veteran_audit.errors import AuditError
from veteran_audit.git import clean_environment, current_commit, decode

MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
MAX_DOWNLOAD_SECONDS = 300
PAGE_MARKERS = ("/tree/", "/blob/", "/commit/", "/pull/", "/-/", "/src/branch/", "/src/commit/")


def looks_remote(target: str) -> bool:
    is_scp_address = re.match(r"^[\w.-]+@[\w.-]+:", target)
    return "://" in target or "::" in target or bool(is_scp_address)


def validate_url(url: str) -> str:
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


def clone_environment(use_my_git: bool) -> dict[str, str]:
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


def clone_command(url: str, destination: Path) -> list[str]:
    return [
        "git",
        "-c", "core.hooksPath=" + os.devnull,
        "clone", "--quiet", "--template=", "--depth", "1", "--single-branch", "--no-tags",
        "--no-recurse-submodules",
        "--config", "core.symlinks=false",
        "--config", "core.hooksPath=" + os.devnull,
        "--", url, str(destination),
    ]  # fmt: skip


def folder_size(folder: Path) -> int:
    total = 0
    for parent, _, names in os.walk(folder):
        for name in names:
            try:
                total += os.lstat(os.path.join(parent, name)).st_size
            except FileNotFoundError:
                continue  # Git renames its temporary files while it downloads.
    return total


def wait_within_limits(process: subprocess.Popen[bytes], folder: Path) -> None:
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


def download(url: str, destination: Path, use_my_git: bool) -> None:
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


def fetch(url: str, destination: Path, use_my_git: bool = False) -> str:
    """Download the repository and return its commit."""
    download(validate_url(url), destination, use_my_git)
    commit = current_commit(destination)
    if commit is None:
        raise AuditError("empty_repository", "The repository has no commits.")
    return commit


def report_name(url: str) -> str:
    """A name for the report's folder, such as github.com-owner-project."""
    parts = urlsplit(url)
    return f"{parts.hostname}{parts.path.rstrip('/')}".removesuffix(".git").replace("/", "-")
