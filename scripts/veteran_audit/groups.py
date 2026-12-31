"""The groups of pillars, and which model reads each one."""

GROUPS = {
    "architecture": {
        "model": "sonnet",
        "pillars": ["solid", "design-patterns", "yagni", "separation", "domain", "consistency"],
    },
    "code": {
        "model": "sonnet",
        "pillars": ["clean-code", "dry", "kiss", "readability", "typing", "formatting"],
    },
    "robustness": {
        "model": "sonnet",
        "pillars": ["error-handling", "performance", "dependencies", "compatibility", "logging"],
    },
    "confidence": {
        "model": "haiku",
        "pillars": ["tests", "regression", "refactoring", "documentation", "decisions"],
    },
    "security": {
        "model": "sonnet",
        "pillars": ["security"],
    },
}
PILLARS = [pillar for group in GROUPS.values() for pillar in group["pillars"]]
STYLE_PILLARS = {
    "design-patterns", "yagni", "consistency", "clean-code", "kiss", "readability", "formatting", "documentation",
}  # fmt: skip
