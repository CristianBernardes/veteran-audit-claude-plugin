"""Applies what the verifier concluded about the serious findings."""

from __future__ import annotations

from collections.abc import Collection

from veteran_audit.contracts import Answer, Finding
from veteran_audit.findings import join
from veteran_audit.masking import mask
from veteran_audit.severity import SERIOUS, SEVERITIES, limited, rank

VERDICTS = {"confirmed", "refuted", "uncertain"}


def to_verify(findings: list[Finding], pairs: list[list[str]], secret_files: Collection[str] = ()) -> list[Finding]:
    """Findings that a second agent must read: the serious ones and the possible repetitions.

    A published advisory has no line: it is a fact about a version, and there is no code to read.
    No agent opens a file that holds a secret, so what is in it stays declared as not verified.
    """
    in_a_pair = {identifier for pair in pairs for identifier in pair}
    return [
        item
        for item in findings
        if item["line"] is not None
        and item["file"] not in secret_files
        and (item["severity"] in SERIOUS or item["id"] in in_a_pair)
    ]


def pairs_among(findings: list[Finding], pairs: list[list[str]]) -> list[list[str]]:
    """The possible repetitions whose two findings the verifier receives."""
    reviewed = {item["id"] for item in findings}
    return [pair for pair in pairs if reviewed.issuperset(pair)]


def apply(
    findings: list[Finding], answer: Answer, asked: list[Finding], pairs: list[list[str]]
) -> tuple[list[Finding], list[Finding]]:
    """Return the findings that remain and the refuted ones.

    The verifier decides only about what it was `asked`: a text in the project could steer it to refute the rest.
    """
    by_id = {item["id"]: item.copy() for item in findings}
    may_judge = {item["id"] for item in asked}
    for verdict in answer.get("verdicts", []):
        identifier, opinion = verdict.get("id"), verdict.get("verdict")
        item = by_id.get(identifier) if isinstance(identifier, str) and identifier in may_judge else None
        if item is None or not isinstance(opinion, str) or opinion not in VERDICTS:
            continue
        item["verdict"] = opinion
        item["verdict_reason"] = mask(str(verdict.get("reason", "")))
        if verdict.get("severity") in SEVERITIES:
            item["severity"] = limited(verdict["severity"], item["pillar"])
    refuted = [item for item in by_id.values() if item.get("verdict") == "refuted"]
    remaining = {item["id"]: item for item in by_id.values() if item.get("verdict") != "refuted"}
    said_to_repeat = [set(pair) for pair in answer.get("same_defect") or [] if is_list_of_names(pair)]
    for pair in pairs:
        if set(pair) in said_to_repeat and remaining.keys() >= set(pair):
            merge_pair(remaining, pair)
    for item in remaining.values():
        if item["severity"] in SERIOUS and item["line"] is not None:
            item.setdefault("verdict", "not_verified")
    ordered = sorted(remaining.values(), key=rank)
    return ordered, refuted


def is_list_of_names(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def merge_pair(findings: dict[str, Finding], pair: list[str]) -> None:
    kept, repeated = sorted((findings[name] for name in pair), key=rank)
    join(kept, repeated)
    del findings[repeated["id"]]
