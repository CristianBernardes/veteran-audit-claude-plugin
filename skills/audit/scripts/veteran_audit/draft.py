"""Builds a complete report from the results, for an agent without our plugin.

A smaller model forgets findings while it writes, or gives up and writes wherever it likes.
With this draft, the first thing it saves is already whole. All it has to do is translate.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from veteran_audit.contracts import Finding, Note, Result
from veteran_audit.markdown import one_line
from veteran_audit.report import place_of
from veteran_audit.severity import SEVERITIES, rank

UNSURE = ("uncertain", "not_verified")
FIRST_TO_FIX = 3


def words(name: str) -> str:
    return name.replace("_", " ").replace("-", " ").capitalize()


def bullets(lines: Iterable[str]) -> list[str]:
    return [f"- {line}" for line in lines] or ["- None."]


def cite(notes: list[Note]) -> list[str]:
    # The groups repeat each other's remarks. A dictionary keeps the order and drops the copies.
    return bullets(dict.fromkeys(f"{one_line(note['text'])} (`{note['file']}`)" for note in notes))


def section(title: str, lines: list[str]) -> list[str]:
    return [f"## {title}", "", *lines, ""]


def summary(findings: list[Finding], totals: dict[str, int]) -> list[str]:
    counts = [f"{number} {level}" for level, number in totals.items()]
    first = [
        f"{number}. {one_line(item['title'])} (`{place_of(item)}`)"
        for number, item in enumerate(sorted(findings, key=rank)[:FIRST_TO_FIX], 1)
    ]
    return [f"{len(findings)} findings: {', '.join(counts)}.", "", "Fix first:", "", *(first or ["Nothing."])]


def describe(finding: Finding) -> list[str]:
    doubt = f" ({words(finding['verdict']).lower()})" if finding.get("verdict") in UNSURE else ""
    weakness = f", {finding['cwe']}" if finding.get("cwe") else ""
    lines = [f"**{one_line(finding['title'])}** (`{place_of(finding)}`{weakness}){doubt}"]
    for field in ("reason", "scenario", "fix"):
        if finding.get(field):
            lines.append(f"- {words(field)}: {one_line(finding[field])}")
    return [*lines, f"- Sources: {', '.join(finding['sources'])}", ""]


def details(findings: list[Finding]) -> list[str]:
    lines: list[str] = []
    for level in SEVERITIES:
        chosen = [item for item in findings if item["severity"] == level]
        if chosen:
            lines += [f"### {words(level)}", "", *(line for item in chosen for line in describe(item))]
    return lines or ["None."]


def coverage(result: Result) -> list[str]:
    facts = result["coverage"]
    read = "not recorded" if facts["files_read"] is None else facts["files_read"]
    exclusions = ", ".join(facts["excluded_by_the_project"]) or "none"
    left_out = ", ".join(f"{number} {words(reason).lower()}" for reason, number in facts["left_out"].items())
    scanners = ", ".join(f"{scanner['name']} ({words(scanner['status']).lower()})" for scanner in facts["scanners"])
    return bullets(
        [
            f"Depth: {facts['depth']}",
            f"Source files: {facts['source_files']}, planned: {facts['files_planned']}, read: {read}",
            f"Reading limits: {words(facts['reading_limits']).lower()}",
            f"Files left out because they hold secrets: {len(facts['files_with_secrets_not_read'])}",
            f"Files left out for other reasons: {left_out or 'none'}",
            *(
                ["The project has more files than the limit, so the rest was not seen"]
                if facts["too_many_files"]
                else []
            ),
            f"Files where the project tells scanners what to ignore: {exclusions}",
            f"Scanners: {scanners or 'none'}",
            f"Missing answers: {', '.join(facts['missing_answers']) or 'none'}",
            f"Findings refuted: {result['refuted']}, rejected: {result['rejected']}",
        ]
    )


def build(result: Result, target: str) -> str:
    findings = result["findings"]
    lines = [
        "# Veteran Audit",
        "",
        *section("Summary", summary(findings, result["totals"])),
        *section(
            "Pillars",
            ["| Pillar | State |", "|---|---|"]
            + [f"| {words(name)} | {words(state)} |" for name, state in result["pillars"].items()],
        ),
        *section("Findings", details(findings)),
        *section("Strengths", cite(result["strengths"])),
        *section("Not proven", cite(result["set_aside"])),
        *section("Coverage", coverage(result)),
        *section(
            "Identification", bullets([f"Date: {date.today()}", f"Commit: {result['commit']}", f"Target: {target}"])
        ),
    ]
    return "\n".join(lines)
