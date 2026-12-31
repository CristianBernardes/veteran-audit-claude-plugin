"""Git calls that never run a program chosen by the audited repository."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from veteran_audit.errors import AuditError

NO_PROGRAMS = ["-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false"]
# Git downloads what is missing from a partial copy, with a program that the repository's own settings can choose.
NO_DOWNLOADS = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
TIMEOUT_SECONDS = 60


def clean_environment() -> dict[str, str]:
    """The person's environment without the GIT_* variables that redirect Git elsewhere."""
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    return environment


def run_git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    command = ["git", "--no-pager", *NO_PROGRAMS, "-C", str(folder), *arguments]
    try:
        return subprocess.run(
            command,
            env={**clean_environment(), **NO_DOWNLOADS},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        raise AuditError("git_missing", "Git is not installed or is not on the PATH.") from None
    except subprocess.TimeoutExpired:
        raise AuditError("git_timeout", f"git {arguments[0]} took too long.") from None


def output_of(folder: Path, *arguments: str) -> str:
    result = run_git(folder, *arguments)
    if result.returncode != 0:
        raise AuditError("git_failed", decode(result.stderr).strip() or f"git {arguments[0]} failed.")
    return decode(result.stdout)


def decode(data: bytes) -> str:
    return data.decode("utf-8", errors="surrogateescape")


def find_repository(folder: Path) -> Path | None:
    """The root of the repository that holds `folder`, or None when there is none.

    Any other failure is raised: a repository that Git refuses to open must not be
    mistaken for a folder without version control.
    """
    result = run_git(folder, "rev-parse", "--show-toplevel")
    if result.returncode == 0:
        return Path(decode(result.stdout).rstrip("\r\n"))
    message = decode(result.stderr).strip()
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
    raise AuditError("git_failed", decode(result.stderr).strip())
