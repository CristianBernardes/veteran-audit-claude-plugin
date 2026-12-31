"""Validates the audit target and downloads it, when it is a URL, without running anything from it."""

from __future__ import annotations

import contextlib
import os
import re
import signal
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from veteran_audit.errors import AuditError
from veteran_audit.git import clean_environment, current_commit, decode, program

MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
MAX_DOWNLOAD_SECONDS = 300
MAX_MESSAGE_BYTES = 500
# An empty file also takes space on the disk, and a small download can hold millions of them.
BYTES_PER_ENTRY = 512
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
            # Without a home, Git finds no saved password (`.netrc`) to send before the person agrees.
            HOME=os.devnull,
            XDG_CONFIG_HOME=os.devnull,
            GIT_ASKPASS="",
            SSH_ASKPASS="",
        )
    return environment


def clone_command(url: str, destination: Path) -> list[str]:
    return [
        program(),
        "-c", "core.hooksPath=" + os.devnull,
        "clone", "--quiet", "--template=", "--depth", "1", "--single-branch", "--no-tags",
        "--no-recurse-submodules",
        "--config", "core.symlinks=false",
        "--config", "core.hooksPath=" + os.devnull,
        "--", url, str(destination),
    ]  # fmt: skip


def folder_size(folder: Path) -> int:
    """What the folder takes on the disk. A part that cannot be measured counts as over the limit."""

    def ignore_only_what_vanished(error: OSError) -> None:
        # Git renames and deletes its temporary files while it downloads.
        if not isinstance(error, FileNotFoundError):
            raise AuditError("too_large", "The repository has folders too deep to measure.") from None

    total = 0
    for parent, folders, names in os.walk(folder, onerror=ignore_only_what_vanished):
        total += BYTES_PER_ENTRY * (len(folders) + len(names))
        for name in names:
            try:
                total += os.lstat(os.path.join(parent, name)).st_size
            except OSError as error:
                ignore_only_what_vanished(error)
    return total


def stop(process: subprocess.Popen[bytes]) -> None:
    """Stop Git and the programs that it started, which would go on downloading."""
    if process.poll() is None:
        if hasattr(os, "killpg"):
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        process.wait()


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


def last_message(path: Path) -> str:
    with path.open("rb") as file:
        file.seek(max(0, path.stat().st_size - MAX_MESSAGE_BYTES))
        return decode(file.read()).strip()


def download(url: str, destination: Path, use_my_git: bool) -> None:
    # Beside the copy, so that what the server writes here also counts for the limit.
    log = destination.parent / "download.log"
    with log.open("wb") as messages:
        process = subprocess.Popen(
            clone_command(url, destination),
            env=clone_environment(use_my_git),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=messages,
            start_new_session=True,
        )
        try:
            wait_within_limits(process, destination.parent)
        finally:
            stop(process)
    if process.returncode != 0:
        raise AuditError("download_failed", last_message(log))


def fetch(url: str, destination: Path, use_my_git: bool = False) -> str:
    """Download the repository and return its commit."""
    download(validate_url(url), destination, use_my_git)
    commit = current_commit(destination)
    if commit is None:
        raise AuditError("empty_repository", "The repository has no commits.")
    return commit


def report_name(url: str) -> str:
    """A name for the report's folder, such as github.com__owner__project."""
    parts = urlsplit(url)
    # Two underscores, because `owner/my-project` and `owner-my/project` must not share a report.
    return f"{parts.hostname}{parts.path.rstrip('/')}".removesuffix(".git").replace("/", "__")
