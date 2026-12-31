"""The private temporary folder that holds everything about one audit until it ends."""

import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

from veteran_audit.errors import AuditError

PREFIX = "veteran-audit-"
MARKER = ".veteran-audit-run"
STATE = "state.json"


def create():
    folder = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    (folder / MARKER).touch()
    for name in ("assignments", "findings", "scans"):
        (folder / name).mkdir()
    return folder


def find(path):
    """Return the audit folder after confirming that `create` made it."""
    folder = Path(path)
    if not folder.name.startswith(PREFIX) or folder.is_symlink() or not (folder / MARKER).is_file():
        raise AuditError("not_an_audit", "This folder was not created by Veteran Audit.")
    return folder.resolve()


def close(path):
    """Delete the audit folder, and refuse any other."""
    folder = find(path)
    if folder.parent != Path(tempfile.gettempdir()).resolve():
        raise AuditError("not_an_audit", "This folder is not in the system's temporary folder.")
    remove_tree(folder)
    return {"closed": str(folder)}


def remove_tree(folder):
    def make_writable_and_retry(function, path, _):
        # Git marks its objects as read-only, and Windows does not delete those.
        os.chmod(path, stat.S_IWRITE)
        function(path)

    handler = "onexc" if sys.version_info >= (3, 12) else "onerror"
    shutil.rmtree(folder, **{handler: make_writable_and_retry})


def write_json(path, data):
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AuditError("step_missing", f"{path.name} does not exist yet. Run the previous step first.") from None
