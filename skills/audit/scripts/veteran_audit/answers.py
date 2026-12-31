"""Checks and saves what an auditor or the verifier answered."""

from __future__ import annotations

import json
import re
from pathlib import Path

from veteran_audit import workspace
from veteran_audit.contracts import Answer, Plan
from veteran_audit.errors import AuditError

VERIFIER = "verifier"
OPTIONAL_LISTS = ("strengths", "set_aside", "same_defect")


def invalid(message: str) -> AuditError:
    return AuditError("invalid_answer", message)


def parse(text: str, required: str) -> Answer:
    """The answer, with its lists in the expected shape, or an error that says what the agent must fix."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise invalid("Your answer must be the JSON object described in your instructions.")
    try:
        answer: Answer = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        raise invalid(f"Your answer is not valid JSON: {error}. Send only the JSON.") from None
    items = answer.get(required)
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise invalid(f"Your answer needs `{required}`: a list of objects, even if it is empty.")
    for name in OPTIONAL_LISTS:
        if not isinstance(answer.get(name) or [], list):
            raise invalid(f"`{name}` must be a list, in the format of your instructions.")
    if not isinstance(answer.get("pillars") or {}, dict):
        raise invalid("`pillars` must be an object with one rating for each pillar.")
    return answer


def read(text: str, required: str) -> tuple[Path, Answer]:
    """Return the audit folder that the answer names and the answer."""
    answer = parse(text, required)
    try:
        run = workspace.find(str(answer.get("run")))
    except AuditError:
        raise invalid("`run` must be the exact path from your assignment.") from None
    return run, answer


def read_file(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def path_for(run: Path, name: str) -> Path:
    """Where the answer of an assignment is saved."""
    if not re.fullmatch(r"[a-z0-9-]+", name) or not (run / "assignments" / f"{name}.md").is_file():
        raise invalid("`assignment` must be the exact name from your assignment.")
    return run / workspace.VERDICT if name == VERIFIER else run / "findings" / f"{name}.json"


def required_list(name: str) -> str:
    return "verdicts" if name == VERIFIER else "findings"


def save(run: Path, name: str, answer: Answer) -> Path:
    path = path_for(run, name)
    workspace.write_json(path, answer)
    return path


def of_auditors(run: Path) -> list[Answer]:
    paths = sorted((run / "findings").glob("*.json"))
    return [parse(read_file(path), required_list(path.stem)) for path in paths]


def of_verifier(run: Path) -> Answer:
    """The verdicts, or an empty answer when the verifier delivered none."""
    path = run / workspace.VERDICT
    return parse(read_file(path), required_list(VERIFIER)) if path.is_file() else {}


def missing(run: Path) -> list[str]:
    """The auditors that did not deliver."""
    plan: Plan = workspace.read_json(run / workspace.PLAN)
    names = [assignment["name"] for assignment in plan["assignments"]]
    return [name for name in names if not path_for(run, name).is_file()]


def require(names: list[str], allow_missing: bool) -> None:
    """An audit without its readings would look finished and say nothing."""
    if names and not allow_missing:
        raise AuditError(
            "answers_missing",
            f"Not done yet: {', '.join(names)}. Do each one first: read its file in `assignments` and deliver its "
            "answer. Only for one that failed twice, repeat this step with --allow-missing.",
        )
