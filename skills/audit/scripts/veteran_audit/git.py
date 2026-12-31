"""Git calls that never run a program chosen by the audited repository."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from veteran_audit.errors import AuditError
from veteran_audit.programs import find_program

SAFE_SETTINGS = {"core.hooksPath": os.devnull, "core.fsmonitor": "false"}
# Git downloads what is missing from a partial copy, with a program that the repository's own settings can choose.
NO_DOWNLOADS = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
TIMEOUT_SECONDS = 60
MAX_MESSAGE = 300


def clean_environment() -> dict[str, str]:
    """The person's environment without the GIT_* variables that redirect Git elsewhere."""
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    return environment


def program() -> str:
    path = find_program("git")
    if path is None:
        raise AuditError("git_missing", "Git is not installed or is not on the PATH.")
    return path


def settings_as_arguments() -> list[str]:
    return [part for name, value in SAFE_SETTINGS.items() for part in ("-c", f"{name}={value}")]


def environment_for_scanners() -> dict[str, str]:
    """The same limits for a scanner that calls Git by itself. Git reads them since version 2.31."""
    environment = {**clean_environment(), **NO_DOWNLOADS, "GIT_CONFIG_COUNT": str(len(SAFE_SETTINGS))}
    for number, (name, value) in enumerate(SAFE_SETTINGS.items()):
        environment.update({f"GIT_CONFIG_KEY_{number}": name, f"GIT_CONFIG_VALUE_{number}": value})
    return environment


def run_git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    command = [program(), "--no-pager", *settings_as_arguments(), "-C", str(folder), *arguments]
    try:
        return subprocess.run(
            command,
            env={**clean_environment(), **NO_DOWNLOADS},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise AuditError("git_timeout", f"git {arguments[0]} took too long.") from None


def output_of(folder: Path, *arguments: str) -> str:
    result = run_git(folder, *arguments)
    if result.returncode != 0:
        raise AuditError("git_failed", message_of(result) or f"git {arguments[0]} failed.")
    return decode(result.stdout)


def decode(data: bytes) -> str:
    return data.decode("utf-8", errors="surrogateescape")


def message_of(result: subprocess.CompletedProcess[bytes]) -> str:
    """Git's explanation, cut short because the audited repository can write part of it."""
    return decode(result.stderr).strip()[:MAX_MESSAGE]


def find_repository(folder: Path) -> Path | None:
    """The root of the repository that holds `folder`, or None when there is none.

    Any other failure is raised: a repository that Git refuses to open must not be
    mistaken for a folder without version control.
    """
    result = run_git(folder, "rev-parse", "--show-toplevel")
    if result.returncode == 0:
        root = Path(decode(result.stdout).rstrip("\r\n"))
        # The repository's own settings can name another folder, and the report would be saved there.
        if not folder.resolve().is_relative_to(root.resolve()):
            raise AuditError("git_refused", "The repository's settings point to a folder outside it.")
        return root
    message = message_of(result)
    if "not a git repository" in message:
        return None
    raise AuditError("git_refused", message or "Git could not open the repository.")


def current_commit(folder: Path) -> str | None:
    """The checked out commit, or None in a repository without commits."""
    result = run_git(folder, "rev-parse", "--verify", "--quiet", "HEAD")
    return decode(result.stdout).strip() if result.returncode == 0 else None


def is_ignored(repository: Path, path: Path) -> bool:
    """Whether Git leaves the path out. A tracked file never counts as ignored."""
    result = run_git(repository, "check-ignore", "--quiet", "--", str(path))
    if result.returncode in (0, 1):
        return result.returncode == 0
    raise AuditError("git_failed", message_of(result))
