"""Checks and saves what an auditor or the verifier answered."""

import json
import re

from veteran_audit import workspace
from veteran_audit.errors import AuditError

VERIFIER = "verifier"


def invalid(message):
    return AuditError("invalid_answer", message)


def read(text, required):
    """Return the audit folder and the answer, or raise with what the agent must fix."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise invalid("Your answer must be the JSON object described in your instructions.")
    try:
        answer = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        raise invalid(f"Your answer is not valid JSON: {error}. Send only the JSON.") from None
    items = answer.get(required)
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise invalid(f"Your answer needs `{required}`: a list of objects, even if it is empty.")
    try:
        run = workspace.find(str(answer.get("run")))
    except AuditError:
        raise invalid("`run` must be the exact path from your assignment.") from None
    return run, answer


def path_for(run, name):
    """Where the answer of an assignment is saved."""
    if not re.fullmatch(r"[a-z0-9-]+", name) or not (run / "assignments" / f"{name}.md").is_file():
        raise invalid("`assignment` must be the exact name from your assignment.")
    return run / "verdict.json" if name == VERIFIER else run / "findings" / f"{name}.json"


def required_list(name):
    return "verdicts" if name == VERIFIER else "findings"


def save(run, name, answer):
    path = path_for(run, name)
    workspace.write_json(path, answer)
    return path
