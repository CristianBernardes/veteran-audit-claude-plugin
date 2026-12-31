"""Saves the report where the audited project's Git never sees it."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any

from veteran_audit.contracts import Finding
from veteran_audit.errors import AuditError, existing_folder
from veteran_audit.git import find_repository, is_ignored
from veteran_audit.markdown import inert
from veteran_audit.masking import mask

REPORT_NAME = "SCRATCHPAD.md"
NOTE_FOLDERS = [".docs", ".notes", ".scratch", ".scratchpad", "notes", "scratch", "docs/private", "docs/local"]
NEW_FOLDERS = [".docs", ".veteran-audit"]
IGNORE_EVERYTHING = "*\n"
START = "<!-- veteran-audit:start -->"
END = "<!-- veteran-audit:end -->"


def is_real_folder(path: Path, root: Path) -> bool:
    """A link could take the report out of the project, to a place that Git does version."""
    return path.is_dir() and path.resolve() == root.resolve() / path.relative_to(root)


def is_protected(folder: Path, root: Path, repository: Path | None) -> bool:
    if not is_real_folder(folder, root) or has_a_twin(folder):
        return False
    if repository:
        return is_ignored(repository, folder / REPORT_NAME)
    return ignores_itself(folder)


def has_a_twin(folder: Path) -> bool:
    """On macOS and Windows, `scratchpad.md` is the same file as ours, and Git may version it."""
    names = {item.name for item in folder.iterdir()} - {REPORT_NAME}
    return REPORT_NAME.casefold() in {name.casefold() for name in names}


def ignores_itself(folder: Path) -> bool:
    rules = folder / ".gitignore"
    return rules.is_file() and "*" in rules.read_text(encoding="utf-8", errors="replace").split()


def choose_folder(project: str | Path) -> tuple[Path, Path | None, Path, bool]:
    """Return the root, its repository, the folder for the report and whether it exists."""
    target = existing_folder(project)
    repository = find_repository(target)
    root = repository or target
    for name in dict.fromkeys([*NOTE_FOLDERS, *NEW_FOLDERS]):
        if is_protected(root / name, root, repository):
            return root, repository, root / name, True
    for name in NEW_FOLDERS:
        if not os.path.lexists(root / name):
            return root, repository, root / name, False
    raise AuditError("no_safe_folder", f"{' and '.join(NEW_FOLDERS)} exist, but Git does not ignore them.")


def report_path(folder: Path, name: str | None) -> Path:
    if name is None:
        return folder / REPORT_NAME
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")
    if not safe_name:
        raise AuditError("invalid_name", "The repository name has no usable characters.")
    return folder / safe_name / REPORT_NAME


def where(target: str | Path, name: str | None = None) -> dict[str, Any]:
    root, _, folder, exists = choose_folder(target)
    return {
        "root": str(root),
        "folder": folder.relative_to(root).as_posix(),
        "report": str(report_path(folder, name)),
        "needs_consent": not exists,
    }


def replace_section(existing: str, report: str) -> str:
    """Swap only our section of the file, leaving what the person wrote as it is."""
    if START in report or END in report:
        raise AuditError("marker_in_report", "The report must not contain the section markers.")
    section = f"{START}\n{report.strip()}\n{END}"
    starts, ends = existing.count(START), existing.count(END)
    if starts == ends == 0:
        gap = "" if not existing else "\n" if existing.endswith("\n") else "\n\n"
        return f"{existing}{gap}{section}\n"
    if starts != 1 or ends != 1 or existing.index(START) > existing.index(END):
        raise AuditError("broken_markers", f"The markers in {REPORT_NAME} were changed. Fix them or move the file.")
    before, rest = existing.split(START)
    return before + section + rest.split(END)[1]


def read_exactly(path: Path) -> str:
    """The file's text with its own line endings, or an empty string when it does not exist."""
    try:
        return path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return ""
    except UnicodeDecodeError:
        raise AuditError("not_utf8", f"{path.name} is not UTF-8, so it was left as it is.") from None


def write_atomically(path: Path, text: str) -> None:
    """Write beside the file and swap, so a failure never leaves half a report."""
    mode = path.stat().st_mode if path.exists() else None
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".veteran-audit-")
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(text.encode("utf-8", errors="replace"))
        if mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def place_of(finding: Finding) -> str:
    if finding["line"]:
        return f"{finding['file']}:{finding['line']}"
    # A published advisory has no line: what locates it is the package.
    return finding.get("package") or finding["file"]


def read_report(path: Path) -> str:
    """The report as it will be saved, so that the check for forgotten findings sees the final text."""
    try:
        return inert(mask(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError) as error:
        raise AuditError("unreadable_report", str(error)) from None


def require_findings(report_file: Path, findings: list[Finding]) -> None:
    """A model may forget findings while it writes, and the person would never know."""
    text = read_report(report_file)
    missing = [f"{place_of(finding)} ({finding['title']})" for finding in findings if not is_cited(finding, text)]
    if missing:
        raise AuditError(
            "report_incomplete",
            f"The report does not mention: {'; '.join(missing)}. Add each one, with its place written "
            "exactly like that (`file:line`), and repeat this step.",
        )


def is_cited(finding: Finding, text: str) -> bool:
    # Line 2 must not count as mentioned because line 20 is, nor `a.py` because `data.py` is.
    return re.search(r"(?<![\w./-])" + re.escape(place_of(finding)) + r"(?!\d)", text) is not None


def save(target: str | Path, report_file: Path, name: str | None = None, create: bool = False) -> dict[str, Any]:
    report = read_report(report_file)
    root, repository, folder, exists = choose_folder(target)
    if not exists:
        if not create:
            raise AuditError(
                "needs_consent",
                f"Nothing was saved: {folder.name}/ does not exist. If the person already allowed the folder, repeat "
                "with --create. Otherwise ask them first.",
            )
        folder.mkdir()
        (folder / ".gitignore").write_text(IGNORE_EVERYTHING, encoding="utf-8")

    path = report_path(folder, name)
    path.parent.mkdir(exist_ok=True)
    if path.is_symlink() or not is_real_folder(path.parent, root):
        raise AuditError("link_in_path", "The report path goes through a link, so nothing was saved.")
    # Checked before writing: a report that Git could see must never reach the disk.
    if repository and not is_ignored(repository, path):
        raise AuditError("not_ignored", "Git would version the report, so nothing was saved.")
    existing = read_exactly(path)
    text = replace_section(existing, report)
    write_atomically(path, text)
    return {
        "report": str(path),
        "updated": bool(existing),
        # In a project received from someone else, that text may pass for ours.
        "has_other_text": bool(text.split(START)[0].strip() or text.split(END)[1].strip()),
        "ignored_by_git": bool(repository),
    }
