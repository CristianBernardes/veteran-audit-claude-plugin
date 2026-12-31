#!/usr/bin/env python3
"""Save the report where the audited project's Git never sees it.

    protect.py where <folder> [--name <repository name>]
    protect.py save <folder> <report file> [--name <repository name>] [--create]

`where` only looks. `save` creates a folder only with --create, which needs the person's yes.
"""

import argparse
import os
import re
import tempfile
from pathlib import Path

from common.cli import AuditError, existing_folder, run
from common.git import find_repository, is_ignored
from common.masking import mask

REPORT_NAME = "SCRATCHPAD.md"
NOTE_FOLDERS = [".docs", ".notes", ".scratch", ".scratchpad", "notes", "scratch", "docs/private", "docs/local"]
NEW_FOLDERS = [".docs", ".veteran-audit"]
IGNORE_EVERYTHING = "*\n"
START = "<!-- veteran-audit:start -->"
END = "<!-- veteran-audit:end -->"


def is_real_folder(path, root):
    """A link could take the report out of the project, to a place that Git does version."""
    return path.is_dir() and path.resolve() == root.resolve() / path.relative_to(root)


def is_protected(folder, root, repository):
    if not is_real_folder(folder, root):
        return False
    if repository:
        return is_ignored(repository, folder / REPORT_NAME)
    return ignores_itself(folder)


def ignores_itself(folder):
    rules = folder / ".gitignore"
    return rules.is_file() and "*" in rules.read_text(encoding="utf-8", errors="replace").split()


def choose_folder(target):
    """Return the root, its repository, the folder for the report and whether it exists."""
    target = existing_folder(target)
    repository = find_repository(target)
    root = repository or target
    for name in NOTE_FOLDERS:
        if is_protected(root / name, root, repository):
            return root, repository, root / name, True
    for name in NEW_FOLDERS:
        if not os.path.lexists(root / name):
            return root, repository, root / name, False
    raise AuditError("no_safe_folder", f"{' and '.join(NEW_FOLDERS)} exist, but Git does not ignore them.")


def report_path(folder, name):
    if name is None:
        return folder / REPORT_NAME
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")
    if not safe_name:
        raise AuditError("invalid_name", "The repository name has no usable characters.")
    return folder / safe_name / REPORT_NAME


def where(target, name=None):
    root, _, folder, exists = choose_folder(target)
    return {
        "root": str(root),
        "folder": folder.relative_to(root).as_posix(),
        "report": str(report_path(folder, name)),
        "needs_consent": not exists,
    }


def replace_section(existing, report):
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


def read_exactly(path):
    """The file's text with its own line endings, or an empty string when it does not exist."""
    try:
        return path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return ""
    except UnicodeDecodeError:
        raise AuditError("not_utf8", f"{path.name} is not UTF-8, so it was left as it is.") from None


def write_atomically(path, text):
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


def save(target, report_file, name=None, create=False):
    try:
        report = mask(Path(report_file).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise AuditError("unreadable_report", str(error)) from None
    root, repository, folder, exists = choose_folder(target)
    if not exists:
        if not create:
            raise AuditError("needs_consent", f"Creating {folder.name}/ needs the person's yes.")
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
    write_atomically(path, replace_section(existing, report))
    return {"report": str(path), "updated": bool(existing), "ignored_by_git": bool(repository)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    looking = commands.add_parser("where")
    saving = commands.add_parser("save")
    for command in (looking, saving):
        command.add_argument("folder")
        command.add_argument("--name", help="repository name, for an audit made from a URL")
    saving.add_argument("report")
    saving.add_argument("--create", action="store_true", help="create the folder; needs the person's yes")
    arguments = parser.parse_args()
    if arguments.command == "where":
        return where(arguments.folder, arguments.name)
    return save(arguments.folder, arguments.report, arguments.name, arguments.create)


if __name__ == "__main__":
    run(main)
