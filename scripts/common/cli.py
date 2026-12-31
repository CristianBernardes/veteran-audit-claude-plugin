"""Input and output shared by the command line scripts."""

import json
import sys
from pathlib import Path


class AuditError(Exception):
    """An expected failure. `code` is stable; the session translates it for the person."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def existing_folder(path):
    folder = Path(path).expanduser().resolve()
    if not folder.is_dir():
        raise AuditError("folder_not_found", "The folder does not exist.")
    return folder


def print_json(data):
    # ASCII output, so a Windows console with a legacy code page cannot fail on it.
    print(json.dumps(data, indent=2))


def run(main):
    """Run a script's main function, reporting expected failures as JSON with exit code 2."""
    if sys.version_info < (3, 9):  # noqa: UP036 - the person may run an older Python
        sys.exit("Veteran Audit needs Python 3.9 or later.")
    try:
        print_json(main())
    except AuditError as error:
        print_json({"error": error.code, "message": str(error)})
        sys.exit(2)
