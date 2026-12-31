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


def apply(findings: list[Finding], answer: Answer) -> tuple[list[Finding], list[Finding]]:
    """Return the findings that remain and the refuted ones. Unknown ids are ignored."""
    by_id = {item["id"]: item.copy() for item in findings}
    for verdict in answer.get("verdicts", []):
        item = by_id.get(str(verdict.get("id")))
        if item is None or verdict.get("verdict") not in VERDICTS:
            continue
        item["verdict"] = verdict["verdict"]
        item["verdict_reason"] = mask(str(verdict.get("reason", "")))
        if verdict.get("severity") in SEVERITIES:
            item["severity"] = limited(verdict["severity"], item["pillar"])
    refuted = [item for item in by_id.values() if item.get("verdict") == "refuted"]
    remaining = {item["id"]: item for item in by_id.values() if item.get("verdict") != "refuted"}
    for pair in filter(None, answer.get("same_defect") or []):
        merge_pair(remaining, pair)
    for item in remaining.values():
        if item["severity"] in SERIOUS and item["line"] is not None:
            item.setdefault("verdict", "not_verified")
    ordered = sorted(remaining.values(), key=rank)
    return ordered, refuted


def merge_pair(findings: dict[str, Finding], pair: object) -> None:
    if not isinstance(pair, list):
        return
    known = [findings[item] for item in pair if isinstance(item, str) and item in findings]
    if len(known) != len(pair) or known[0] is known[-1]:
        return
    kept, repeated = sorted((known[0], known[-1]), key=rank)
    if kept["file"] == repeated["file"]:
        join(kept, repeated)
        del findings[repeated["id"]]
