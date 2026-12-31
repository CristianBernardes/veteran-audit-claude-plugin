"""How serious a finding is, and the most that each kind of pillar can reach."""

from __future__ import annotations

from veteran_audit.contracts import Finding
from veteran_audit.groups import STYLE_PILLARS

SEVERITIES = ["critical", "high", "medium", "low"]
SERIOUS = {"critical", "high"}


def rank(finding: Finding) -> int:
    """The position from the worst to the mildest, to sort findings."""
    return SEVERITIES.index(finding["severity"])


def limited(severity: str, pillar: str) -> str:
    """A matter of style never competes with a real failure, whoever judged it."""
    return "medium" if pillar in STYLE_PILLARS and severity in SERIOUS else severity
