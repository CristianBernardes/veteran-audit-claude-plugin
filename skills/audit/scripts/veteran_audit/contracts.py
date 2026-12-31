"""The shape of the data that one step hands to the next."""

from __future__ import annotations

from typing import Any, TypedDict

# Written by a model or by an external tool: nothing in them is trusted before it is checked.
Answer = dict[str, Any]
RawFinding = dict[str, Any]


class Place(TypedDict):
    file: str
    line: int | None


class Finding(Place, total=False):
    id: str
    pillar: str
    severity: str
    title: str
    reason: str
    scenario: str
    fix: str
    cwe: str
    package: str
    sources: list[str]
    verdict: str
    verdict_reason: str


class Rejection(TypedDict):
    source: str
    position: int
    reason: str


class Merged(TypedDict):
    totals: dict[str, int]
    findings: list[Finding]
    possible_duplicates: list[list[str]]
    rejected: list[Rejection]


class Note(TypedDict):
    file: str
    text: str


class ListedFile(TypedDict):
    path: str
    lines: int


class Source(ListedFile):
    language: str
    changes: int
    sensitive: bool


class Feature(TypedDict):
    count: int
    examples: list[str]


class Inventory(TypedDict):
    path: str
    commit: str | None
    versioned: bool
    has_history: bool
    system: str
    files: int
    truncated: bool
    skipped: dict[str, int]
    source_files: int
    source_lines: int
    languages: dict[str, dict[str, int]]
    features: dict[str, Feature]
    sources: list[Source]
    project_files: list[str]
    tools: list[dict[str, Any]]


class State(TypedDict):
    project: str
    report_root: str
    report_name: str | None
    adapter: str


class ScannerResult(TypedDict, total=False):
    name: str
    status: str
    exit_code: int
    message: str


class Coverage(TypedDict, total=False):
    depth: str
    source_files: int
    files_planned: int
    files_read: int | None
    files_with_secrets_not_read: list[str]
    scanners: list[ScannerResult]
    reading_limits: str
    excluded_by_the_project: list[str]
    left_out: dict[str, int]
    too_many_files: bool
    missing_answers: list[str]


class Assignment(TypedDict, total=False):
    name: str
    model: str
    level: str
    file: str
    pillars: list[str]


class Plan(TypedDict):
    assignments: list[Assignment]
    files_planned: int


class Result(TypedDict):
    commit: str | None
    totals: dict[str, int]
    findings: list[Finding]
    refuted: int
    rejected: int
    pillars: dict[str, str]
    strengths: list[Note]
    set_aside: list[Note]
    coverage: Coverage
    write_report_to: str
