#!/usr/bin/env python3
"""Claude Code hook: keeps our agents inside the audited project, and records what they read.

Text in the project may try to make an agent read something else, such as a private key.
The hook decides by the path alone, so no text can talk it out of the rule.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Optional

from veteran_audit import workspace
from veteran_audit.agents import AGENTS
from veteran_audit.errors import AuditError

Event = dict[str, Any]
Judgement = Optional[tuple[str, str]]


def open_audits() -> dict[Path, Path]:
    """The audits in progress, with the project that each one covers."""
    audits = {}
    for folder in Path(tempfile.gettempdir()).glob(workspace.PREFIX + "*"):
        try:
            run = workspace.find(folder)
            audits[run] = Path(workspace.read_state(run)["project"]).resolve()
        except (AuditError, OSError, ValueError, KeyError, TypeError):
            continue  # Another user's folder, or an audit that is still starting.
    return audits


def requested_paths(event: Event) -> set[Path]:
    """Every place the tool could open. With a link before `..`, two readings of the same path differ."""
    arguments = event["tool_input"]
    given = str(arguments.get("file_path") or arguments.get("path") or "").strip()
    path = Path(event["cwd"], os.path.expanduser(given))
    # Glob accepts a folder inside the pattern, which could point anywhere.
    if event["tool_name"] == "Glob":
        path = path / os.path.expanduser(str(arguments.get("pattern", "")).split("*")[0].strip())
    return {path.resolve(), Path(os.path.normpath(path)).resolve()}


def leaves_the_folder(event: Event) -> bool:
    """A pattern may hide a way out after its first wildcard, where `requested_paths` cannot follow it."""
    pattern = str(event["tool_input"].get("pattern", ""))
    return event["tool_name"] == "Glob" and re.search(r"\*.*\.\.|[{,]\s*[/~]|[{,]\s*\.\.", pattern) is not None


def as_the_disk_sees(path: Path) -> Path:
    """macOS and Windows open `.ENV` as `.env`, and macOS writes accents in two ways."""
    return Path(unicodedata.normalize("NFC", str(path)).casefold())


def shows_a_secret(event: Event, path: Path, secret_files: set[Path]) -> bool:
    """Whether the answer would hold text of a file with a secret. The names of the files are harmless."""
    wanted, closed = as_the_disk_sees(path), {as_the_disk_sees(file) for file in secret_files}
    if event["tool_name"] == "Read":
        return wanted in closed
    shows_lines = event["tool_name"] == "Grep" and event["tool_input"].get("output_mode") == "content"
    return shows_lines and any(file.is_relative_to(wanted) for file in closed)


def files_with_secrets(run: Path, project: Path) -> set[Path]:
    plan = run / workspace.PLAN
    names = workspace.read_json(plan)["coverage"]["files_with_secrets_not_read"] if plan.is_file() else []
    return {project / name for name in names}


def record(run: Path, names: list[str]) -> None:
    with (run / workspace.READ_LOG).open("a", encoding="utf-8", errors="replace") as log:
        log.writelines(f"{name}\n" for name in names)


def judge_read(event: Event) -> Judgement:
    """Return the decision and its reason, or None to leave it to the person's own settings."""
    audits = open_audits()
    if not audits:
        return None
    paths = requested_paths(event)
    if any({path.parent for path in paths} == {run / "assignments"} for run in audits):
        return "allow", "Instructions of the audit."
    # An audit that was interrupted stays open, so more than one may cover the same project.
    covering = {run: project for run, project in audits.items() if all(path.is_relative_to(project) for path in paths)}
    if not covering or leaves_the_folder(event):
        return "deny", "Outside the audited project. Stay inside it."
    secret_files = {file for run, project in covering.items() for file in files_with_secrets(run, project)}
    if any(shows_a_secret(event, path, secret_files) for path in paths):
        return "deny", (
            "This would show a file that holds a secret, so no agent reads it. Go on without it. To search a folder "
            "that has one, use the output mode `files_with_matches`, or search the other files one by one."
        )
    if event["tool_name"] == "Read":
        for run, project in covering.items():
            record(run, [path.relative_to(project).as_posix() for path in paths if path.is_file()])
    return "allow", "File of the audited project."


def judge_write(event: Event) -> Judgement:
    """The session may write one file without a question: the draft of the report."""
    paths = requested_paths(event)
    if paths <= {run / workspace.REPORT for run in open_audits()}:
        return "allow", "Draft of the audit report."
    return None


def main() -> None:
    event = json.load(sys.stdin)
    judgement: Judgement = None
    if event["tool_name"] == "Write":
        judgement = judge_write(event)
    elif event.get("agent_type") in AGENTS:
        try:
            judgement = judge_read(event)
        except Exception as error:  # noqa: BLE001 - a guard that fails must close the door, not open it
            judgement = "deny", f"The audit could not check this reading ({type(error).__name__}). Go on without it."
    if judgement:
        decision, reason = judgement
        output = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
        print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
