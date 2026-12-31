#!/usr/bin/env python3
"""Check, merge and mask the findings of every source.

    consolidate.py <project folder> <findings file>...

Accepted files, told apart by extension:
    .json   a list of findings written by our auditors
    .jsonl  the results of the claude-security plugin
    .sarif  the results of Gitleaks, Semgrep, OSV-Scanner, Trivy or any other SARIF tool
"""

import argparse
import re
from itertools import combinations
from pathlib import Path

from common.cli import existing_folder, run
from common.masking import mask
from common.sources import load

SEVERITIES = ["critical", "high", "medium", "low"]
STYLE_PILLARS = {
    "design-patterns", "yagni", "consistency", "clean-code", "kiss", "readability", "formatting", "documentation",
}  # fmt: skip
PILLARS = STYLE_PILLARS | {
    "solid", "separation", "domain", "dry", "typing", "error-handling", "performance", "dependencies",
    "compatibility", "logging", "tests", "regression", "refactoring", "decisions", "security",
}  # fmt: skip
TEXT_FIELDS = ["title", "reason", "scenario", "fix"]
NEARBY_LINES = 3


class RejectedFindingError(Exception):
    """A finding without valid evidence. It is reported apart, never dropped in silence."""


def locate(root, name):
    """The finding's file as a path relative to the project, or None if it is not a file in it."""
    if not isinstance(name, str) or not name or "\0" in name:
        return None
    path = (root / name).resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) and path.is_file() else None


def validate_fields(finding):
    if not isinstance(finding, dict):
        raise RejectedFindingError("not_an_object")
    if finding.get("pillar") not in PILLARS:
        raise RejectedFindingError("unknown_pillar")
    if finding.get("severity") not in SEVERITIES:
        raise RejectedFindingError("unknown_severity")
    if not all(isinstance(finding.get(field), str) and finding[field].strip() for field in ("title", "reason")):
        raise RejectedFindingError("no_explanation")


def validate_place(finding, root):
    """Return the file and line of the finding after confirming that both exist."""
    file = locate(root, finding.get("file"))
    if file is None:
        raise RejectedFindingError("file_not_found")
    if finding.get("whole_file"):
        return file, None  # A vulnerable package, for instance, belongs to the whole lockfile.
    line = finding.get("line")
    if not has_line(root / file, line):
        raise RejectedFindingError("line_not_found")
    return file, line


def limit_severity(finding):
    severity = finding["severity"]
    is_too_high = SEVERITIES.index(severity) < SEVERITIES.index("medium")
    return "medium" if finding["pillar"] in STYLE_PILLARS and is_too_high else severity


def check(finding, root):
    """Return the finding ready for the report, or raise RejectedFindingError with the reason."""
    validate_fields(finding)
    file, line = validate_place(finding, root)
    checked = {"pillar": finding["pillar"], "severity": limit_severity(finding), "file": file, "line": line}
    checked.update({field: mask(finding[field]) for field in TEXT_FIELDS if isinstance(finding.get(field), str)})
    if isinstance(finding.get("cwe"), str) and re.fullmatch(r"CWE-\d+", finding["cwe"]):
        checked["cwe"] = finding["cwe"]
    checked["sources"] = finding["sources"]
    return checked


def has_line(path, line):
    if not isinstance(line, int) or isinstance(line, bool) or line < 1:
        return False
    return line <= len(path.read_bytes().splitlines())


def same_place(first, second, distance):
    if first["file"] != second["file"]:
        return False
    if first["line"] is None or second["line"] is None:
        return first["line"] == second["line"]
    return abs(first["line"] - second["line"]) <= distance


def is_same_defect(first, second):
    """True only when it is safe to merge without reading the code."""
    if first["line"] is None:
        return same_place(first, second, 0) and first["title"] == second["title"]
    if first.get("cwe") and first.get("cwe") == second.get("cwe"):
        from_different_sources = set(first["sources"]).isdisjoint(second["sources"])
        return from_different_sources and same_place(first, second, NEARBY_LINES)
    return first["title"] == second["title"] and same_place(first, second, 0)


def merge(findings):
    """Join repeated findings, keeping the most severe text and every source."""
    merged = []
    for finding in sorted(findings, key=lambda item: SEVERITIES.index(item["severity"])):
        known = next((item for item in merged if is_same_defect(item, finding)), None)
        if known is None:
            merged.append(dict(finding))
        else:
            known["sources"] = sorted(set(known["sources"]) | set(finding["sources"]))
            for field in (*TEXT_FIELDS, "cwe"):
                if field in finding:
                    known.setdefault(field, finding[field])
    merged.sort(key=lambda item: (SEVERITIES.index(item["severity"]), item["file"], item["line"] or 0))
    for number, finding in enumerate(merged, start=1):
        finding["id"] = f"V{number}"
    return merged


def pairs_to_review(findings):
    """Different defects can share a line, so these pairs need someone to read the code."""
    return [
        [first["id"], second["id"]]
        for first, second in combinations(findings, 2)
        if first["line"] is not None and same_place(first, second, 0)
    ]


def consolidate(root, paths):
    root = existing_folder(root)
    accepted, rejected = [], []
    for path in paths:
        for position, finding in enumerate(load(path), start=1):
            try:
                accepted.append(check(finding, root))
            except RejectedFindingError as rejection:
                rejected.append({"source": Path(path).name, "position": position, "reason": str(rejection)})
    findings = merge(accepted)
    return {
        "totals": {severity: sum(item["severity"] == severity for item in findings) for severity in SEVERITIES},
        "findings": findings,
        "possible_duplicates": pairs_to_review(findings),
        "rejected": rejected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("findings", nargs="+")
    arguments = parser.parse_args()
    return consolidate(arguments.folder, arguments.findings)


if __name__ == "__main__":
    run(main)
