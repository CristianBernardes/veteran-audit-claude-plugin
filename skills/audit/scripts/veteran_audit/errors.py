"""Expected failures and the check that every module shares."""

from __future__ import annotations

from pathlib import Path


class AuditError(Exception):
    """An expected failure. `code` is stable; the session translates it for the person."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def existing_folder(path: str | Path) -> Path:
    folder = Path(path).expanduser().resolve()
    if not folder.is_dir():
        raise AuditError("folder_not_found", "The folder does not exist.")
    return folder
