"""Accepts a finding only when the file, the line and the quoted code really exist."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from veteran_audit.contracts import Finding, RawFinding
from veteran_audit.groups import PILLARS
from veteran_audit.masking import mask
from veteran_audit.severity import SEVERITIES, limited

TEXT_FIELDS: tuple[Literal["title", "reason", "scenario", "fix"], ...] = ("title", "reason", "scenario", "fix")
NEARBY_LINES = 3
UNKNOWN_PILLAR = "unknown_pillar"


class RejectedFindingError(Exception):
    """A finding without valid evidence. It is reported apart, never dropped in silence."""


def locate(root: Path, name: object) -> str | None:
    """The finding's file as a path relative to the project, or None if it is not a file in it."""
    if not isinstance(name, str) or not name or "\0" in name:
        return None
    try:
        path = (root / name).resolve()
        return path.relative_to(root).as_posix() if path.is_relative_to(root) and path.is_file() else None
    except (OSError, RuntimeError):
        return None  # Too long for a name, or a link that leads to itself.


def validate_fields(finding: object) -> None:
    if not isinstance(finding, dict):
        raise RejectedFindingError("not_an_object")
    if finding.get("pillar") not in PILLARS:
        raise RejectedFindingError(UNKNOWN_PILLAR)
    if finding.get("severity") not in SEVERITIES:
        raise RejectedFindingError("unknown_severity")
    if not all(isinstance(finding.get(field), str) and finding[field].strip() for field in ("title", "reason")):
        raise RejectedFindingError("no_explanation")


def validate_place(finding: RawFinding, root: Path, project_files: set[str]) -> tuple[str, int | None]:
    """Return the file and line of the finding after confirming that both exist."""
    file = locate(root, finding.get("file"))
    if file is None:
        raise RejectedFindingError("file_not_found")
    if file not in project_files:
        raise RejectedFindingError("not_a_project_file")  # Such as a local .env that Git ignores.
    if finding.get("whole_file"):
        return file, None  # A vulnerable package, for instance, belongs to the whole lockfile.
    line = finding.get("line")
    if not isinstance(line, int) or isinstance(line, bool) or not 1 <= line <= len(lines_of(root / file)):
        raise RejectedFindingError("line_not_found")
    return file, line


def lines_of(path: Path) -> list[bytes]:
    """The lines as an agent's tools count them. A lone carriage return does not start a new one."""
    lines = path.read_bytes().split(b"\n")
    return lines if lines[-1] else lines[:-1]


def comparable(text: str, ascii_only: bool) -> str:
    text = "".join(text.split())
    return text.encode("ascii", "ignore").decode() if ascii_only else text


def line_of_quote(path: Path, line: int, quote: str) -> int | None:
    """The line, close to the one given, that really holds the quoted code, or None.

    Agents copy code well and count lines badly, so the quote is the proof and the number is a hint.
    """
    texts = [item.decode("utf-8", errors="replace") for item in lines_of(path)]
    # Old systems use other encodings, and each tool shows their accents in its own way.
    ascii_only = any("\ufffd" in text for text in texts)
    lines = [comparable(text, ascii_only) for text in texts]
    wanted = comparable(next(iter(quote.strip().splitlines()), ""), ascii_only)
    nearby = range(max(1, line - NEARBY_LINES), min(len(lines), line + NEARBY_LINES) + 1)
    matches = [number for number in nearby if wanted and wanted in lines[number - 1]]
    return min(matches, key=lambda number: abs(number - line), default=None)


def validate_quote(finding: RawFinding, path: Path, line: int | None) -> int | None:
    """Our auditors must quote the code. Scanners and partners read it by themselves."""
    if not finding.get("needs_quote"):
        return line
    quote = finding.get("quote")
    found = line_of_quote(path, line, quote) if isinstance(quote, str) and line else None
    if found is None:
        raise RejectedFindingError("quote_not_found")
    return found


def check(finding: RawFinding, root: Path, project_files: set[str]) -> Finding:
    """Return the finding ready for the report, or raise RejectedFindingError with the reason."""
    validate_fields(finding)
    file, line = validate_place(finding, root, project_files)
    line = validate_quote(finding, root / file, line)
    checked = Finding(
        pillar=finding["pillar"],
        severity=limited(finding["severity"], finding["pillar"]),
        file=file,
        line=line,
        sources=finding["sources"],
    )
    for field in TEXT_FIELDS:
        if isinstance(finding.get(field), str):
            checked[field] = mask(finding[field])
    if isinstance(finding.get("cwe"), str) and re.fullmatch(r"CWE-\d+", finding["cwe"]):
        checked["cwe"] = finding["cwe"]
    return checked
