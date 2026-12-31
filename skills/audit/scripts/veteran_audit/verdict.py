"""Applies what the verifier concluded about the serious findings."""

from veteran_audit.findings import SEVERITIES, join

SERIOUS = {"critical", "high"}
VERDICTS = {"confirmed", "refuted", "uncertain"}


def to_verify(findings, pairs):
    """Findings that a second agent must read: the serious ones and the possible repetitions.

    A published advisory has no line: it is a fact about a version, and there is no code to read.
    """
    in_a_pair = {identifier for pair in pairs for identifier in pair}
    return [
        item
        for item in findings
        if item["line"] is not None and (item["severity"] in SERIOUS or item["id"] in in_a_pair)
    ]


def apply(findings, answer):
    """Return the findings that remain and the refuted ones. Unknown ids are ignored."""
    by_id = {item["id"]: dict(item) for item in findings}
    for verdict in answer.get("verdicts", []):
        item = by_id.get(verdict.get("id"))
        if item is None or verdict.get("verdict") not in VERDICTS:
            continue
        item["verdict"] = verdict["verdict"]
        item["verdict_reason"] = str(verdict.get("reason", ""))
        if verdict.get("severity") in SEVERITIES:
            item["severity"] = verdict["severity"]
    refuted = [item for item in by_id.values() if item.get("verdict") == "refuted"]
    remaining = {item["id"]: item for item in by_id.values() if item.get("verdict") != "refuted"}
    for pair in filter(None, answer.get("same_defect", [])):
        merge_pair(remaining, pair)
    for item in remaining.values():
        if item["severity"] in SERIOUS and item["line"] is not None:
            item.setdefault("verdict", "not_verified")
    ordered = sorted(remaining.values(), key=lambda item: SEVERITIES.index(item["severity"]))
    return ordered, refuted


def merge_pair(findings, pair):
    known = [findings[item] for item in pair if isinstance(item, str) and item in findings]
    if len(known) != len(pair) or known[0] is known[-1]:
        return
    kept, repeated = sorted((known[0], known[-1]), key=lambda item: SEVERITIES.index(item["severity"]))
    if kept["file"] == repeated["file"]:
        join(kept, repeated)
        del findings[repeated["id"]]
