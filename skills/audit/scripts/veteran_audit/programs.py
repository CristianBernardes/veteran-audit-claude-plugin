"""Finds the programs that we run, never inside the audited project."""

from __future__ import annotations

import os


def find_program(name: str) -> str | None:
    """The full path of a program, or None when it is not installed.

    Windows looks in the current folder before the PATH, and that folder is often the audited project,
    which could hold its own `git.exe`. Only the absolute folders of the PATH count here.
    """
    endings = os.environ.get("PATHEXT", ".EXE").split(os.pathsep) if os.name == "nt" else [""]
    for folder in filter(os.path.isabs, os.environ.get("PATH", "").split(os.pathsep)):
        for ending in endings:
            path = os.path.join(folder, name + ending)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None
