"""The private temporary folder that holds everything about one audit until it ends."""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

from veteran_audit.contracts import State
from veteran_audit.errors import AuditError

PREFIX = "veteran-audit-"
MARKER = ".veteran-audit-run"
# The files of an audit, in the order in which the steps write them.
STATE = "state.json"
INVENTORY = "inventory.json"
PLAN = "plan.json"
SCAN = "scan.json"
READ_LOG = "files_read.txt"
MERGED = "merged.json"
VERDICT = "verdict.json"
FINISHED = "finished.json"
DRAFT = "draft.md"
REPORT = "report.md"
SAVED = "saved"


def create() -> Path:
    folder = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    (folder / MARKER).touch()
    for name in ("assignments", "findings", "scans"):
        (folder / name).mkdir()
    return folder


def find(path: str | Path) -> Path:
    """Return the audit folder after confirming that `create` made it."""
    folder = Path(path)
    if not folder.name.startswith(PREFIX) or folder.is_symlink() or not (folder / MARKER).is_file():
        raise AuditError("not_an_audit", "This folder was not created by Veteran Audit.")
    return folder.resolve()


def close(path: str | Path) -> Path:
    """Delete the audit folder, and refuse any other."""
    folder = find(path)
    if folder.parent != Path(tempfile.gettempdir()).resolve():
        raise AuditError("not_an_audit", "This folder is not in the system's temporary folder.")
    remove_tree(folder)
    return folder


def remove_tree(folder: Path) -> None:
    def make_writable_and_retry(function: Callable[[str], object], path: str, _: object) -> None:
        # Git marks its objects as read-only, and Windows does not delete those.
        os.chmod(path, stat.S_IWRITE)
        function(path)

    if sys.version_info >= (3, 12):
        shutil.rmtree(folder, onexc=make_writable_and_retry)
    else:
        shutil.rmtree(folder, onerror=make_writable_and_retry)


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def read_state(run: Path) -> State:
    state: State = read_json(run / STATE)
    return state


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AuditError("step_missing", f"{path.name} does not exist yet. Run the previous step first.") from None
