"""The state of each pillar and the remarks that are not defects."""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path

from veteran_audit.contracts import Answer, Finding, Note
from veteran_audit.evidence import locate
from veteran_audit.groups import PILLARS
from veteran_audit.masking import mask

# From the least to the most serious, so the worst opinion wins.
RATINGS = ["not_assessed", "meets", "partly_meets", "fails"]


def rate_pillars(answers: list[Answer], findings: list[Finding]) -> dict[str, str]:
    """The state of each pillar. What nobody examined is never shown as good."""
    ratings = dict.fromkeys(PILLARS, "not_assessed")
    for answer in answers:
        for pillar, rating in (answer.get("pillars") or {}).items():
            if pillar in ratings and rating in RATINGS:
                ratings[pillar] = max(ratings[pillar], rating, key=RATINGS.index)
    for finding in findings:
        if ratings[finding["pillar"]] in ("not_assessed", "meets") and finding["severity"] != "low":
            ratings[finding["pillar"]] = "partly_meets"
    return ratings


def collect_notes(answers: list[Answer], root: str | Path, field: str, project_files: Collection[str]) -> list[Note]:
    """Strengths or doubts, under the same rule as the findings: the file must exist and belong to the project."""
    notes = [item for answer in answers for item in answer.get(field) or [] if isinstance(item, dict)]
    located = [(locate(Path(root), item.get("file")), item) for item in notes]
    return [
        {"file": file, "text": mask(str(item.get("text", "")))}
        for file, item in located
        if file is not None and file in project_files
    ]
