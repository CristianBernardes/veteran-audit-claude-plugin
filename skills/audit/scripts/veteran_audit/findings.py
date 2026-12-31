"""Joins the findings of every source, so that one defect appears once."""

from __future__ import annotations

import re
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
from typing import Literal

from veteran_audit.contracts import Finding, Merged, Rejection
from veteran_audit.errors import existing_folder
from veteran_audit.evidence import NEARBY_LINES, TEXT_FIELDS, RejectedFindingError, check
from veteran_audit.severity import SEVERITIES, rank
from veteran_audit.sources import load

DETAIL_FIELDS: tuple[Literal["title", "reason", "scenario", "fix", "cwe"], ...] = (*TEXT_FIELDS, "cwe")
PACKAGE = re.compile(r"Package '([^']+@[^']+)' is vulnerable")


def same_place(first: Finding, second: Finding, distance: int) -> bool:
    if first["file"] != second["file"]:
        return False
    if first["line"] is None or second["line"] is None:
        return first["line"] == second["line"]
    return abs(first["line"] - second["line"]) <= distance


def is_same_defect(first: Finding, second: Finding) -> bool:
    """True only when it is safe to merge without reading the code."""
    if first["line"] is None:
        return same_place(first, second, 0) and first["title"] == second["title"]
    if first.get("cwe") and first.get("cwe") == second.get("cwe"):
        # One source that names two nearby lines has told two defects apart.
        from_different_sources = set(first["sources"]).isdisjoint(second["sources"])
        return same_place(first, second, NEARBY_LINES if from_different_sources else 0)
    return first["title"] == second["title"] and same_place(first, second, 0)


def join(kept: Finding, repeated: Finding) -> None:
    """Add to `kept` the sources and the details that only the repeated finding has."""
    kept["sources"] = sorted(set(kept["sources"]) | set(repeated["sources"]))
    for field in DETAIL_FIELDS:
        if field in repeated and field not in kept:
            kept[field] = repeated[field]


def vulnerable_package(finding: Finding) -> str | None:
    """The package that a dependency scanner blames, such as `flask@2.0.1`, or None."""
    match = PACKAGE.search(finding["reason"]) if finding["line"] is None else None
    return match.group(1) if match else None


def group_packages(findings: list[Finding]) -> list[Finding]:
    """One finding per vulnerable package, because one update solves all of its advisories."""
    others: list[Finding] = []
    packages: dict[tuple[str, str], list[Finding]] = {}
    for finding in findings:
        package = vulnerable_package(finding)
        if package is None:
            others.append(finding)
        else:
            packages.setdefault((finding["file"], package), []).append(finding)
    for (_, package), advisories in packages.items():
        worst = min(advisories, key=rank)
        titles = [item["title"] for item in advisories]
        summary = worst.copy()
        name = package.rsplit("@", 1)[0]  # An npm scope starts with another `@`.
        summary["pillar"] = "dependencies"
        summary["package"] = name
        summary["title"] = f"{package} has {len(advisories)} known vulnerabilities"
        summary["reason"] = "; ".join(titles)
        summary["fix"] = f"Update {name}"
        others.append(summary)
    return others


def merge(findings: list[Finding]) -> list[Finding]:
    """Join repeated findings, keeping the most severe text and every source."""
    merged: list[Finding] = []
    for finding in sorted(findings, key=rank):
        known = next((item for item in merged if is_same_defect(item, finding)), None)
        if known is None:
            merged.append(finding.copy())
        else:
            join(known, finding)
    merged.sort(key=lambda item: (rank(item), item["file"], item["line"] or 0))
    for number, finding in enumerate(merged, start=1):
        finding["id"] = f"V{number}"
    return merged


def pairs_to_review(findings: list[Finding]) -> list[list[str]]:
    """Different defects can share a line, so these pairs need someone to read the code."""
    return [
        [first["id"], second["id"]]
        for first, second in combinations(findings, 2)
        if first["line"] is not None and same_place(first, second, 0)
    ]


def count_by_severity(findings: list[Finding]) -> dict[str, int]:
    return {severity: sum(item["severity"] == severity for item in findings) for severity in SEVERITIES}


def consolidate(project: str | Path, paths: Iterable[str | Path], project_files: set[str]) -> Merged:
    root = existing_folder(project)
    accepted: list[Finding] = []
    rejected: list[Rejection] = []
    for path in paths:
        for position, finding in enumerate(load(path), start=1):
            try:
                accepted.append(check(finding, root, project_files))
            except RejectedFindingError as rejection:
                rejected.append({"source": Path(path).name, "position": position, "reason": str(rejection)})
    findings = merge(group_packages(accepted))
    return {
        "totals": count_by_severity(findings),
        "findings": findings,
        "possible_duplicates": pairs_to_review(findings),
        "rejected": rejected,
    }
