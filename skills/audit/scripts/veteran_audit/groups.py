"""The groups of pillars, and how strong the model that reads each one must be."""

from __future__ import annotations

from typing import TypedDict


class Group(TypedDict):
    level: str
    pillars: list[str]


GROUPS: dict[str, Group] = {
    "architecture": {
        "level": "medium",
        "pillars": ["solid", "design-patterns", "yagni", "separation", "domain", "consistency"],
    },
    "code": {
        "level": "medium",
        "pillars": ["clean-code", "dry", "kiss", "readability", "typing", "formatting"],
    },
    "robustness": {
        "level": "medium",
        "pillars": ["error-handling", "performance", "dependencies", "compatibility", "logging"],
    },
    "confidence": {
        "level": "light",
        "pillars": ["tests", "regression", "refactoring", "documentation", "decisions"],
    },
    "security": {
        "level": "medium",
        "pillars": ["security"],
    },
}
PILLARS = [pillar for group in GROUPS.values() for pillar in group["pillars"]]
STYLE_PILLARS = {
    "design-patterns", "yagni", "consistency", "clean-code", "kiss", "readability", "formatting", "documentation",
}  # fmt: skip
