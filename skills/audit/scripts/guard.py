#!/usr/bin/env python3
"""Claude Code hook: keeps our agents inside the audited project, and records what they read.

Text in the project may try to make an agent read something else, such as a private key.
The hook decides by the path alone, so no text can talk it out of the rule.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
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
        except (AuditError, OSError, ValueError, KeyError):
            continue  # Another user's folder, or an audit that is still starting.
    return audits


def requested_path(event: Event) -> Path:
    arguments = event["tool_input"]
    path = Path(event["cwd"], arguments.get("file_path") or arguments.get("path") or "")
    # Glob accepts a folder inside the pattern, which could point anywhere.
    if event["tool_name"] == "Glob":
        path = path / str(arguments.get("pattern", "")).split("*")[0]
    return path.resolve()


def leaves_the_folder(event: Event) -> bool:
    """A pattern may hide a way out after its first wildcard, where `requested_path` cannot follow it."""
    pattern = str(event["tool_input"].get("pattern", ""))
    return event["tool_name"] == "Glob" and re.search(r"\*.*\.\.|[{,]\s*[/~]|[{,]\s*\.\.", pattern) is not None


def shows_a_secret(event: Event, path: Path, secret_files: set[Path]) -> bool:
    """Whether the answer would hold text of a file with a secret. The names of the files are harmless."""
    if event["tool_name"] == "Read":
        return path in secret_files
    shows_lines = event["tool_name"] == "Grep" and event["tool_input"].get("output_mode") == "content"
    return shows_lines and any(file.is_relative_to(path) for file in secret_files)


def files_with_secrets(run: Path, project: Path) -> set[Path]:
    plan = run / workspace.PLAN
    names = workspace.read_json(plan)["coverage"]["files_with_secrets_not_read"] if plan.is_file() else []
    return {project / name for name in names}


def judge_read(event: Event) -> Judgement:
    """Return the decision and its reason, or None to leave it to the person's own settings."""
    audits = open_audits()
    if not audits:
        return None
    path = requested_path(event)
    if any(path.parent == run / "assignments" for run in audits):
        return "allow", "Instructions of the audit."
    # An audit that was interrupted stays open, so more than one may cover the same project.
    covering = {run: project for run, project in audits.items() if path.is_relative_to(project)}
    if not covering or leaves_the_folder(event):
        return "deny", "Outside the audited project. Stay inside it."
    if any(shows_a_secret(event, path, files_with_secrets(run, project)) for run, project in covering.items()):
        return "deny", (
            "This would show a file that holds a secret, so no agent reads it. Go on without it. To search a folder "
            "that has one, use the output mode `files_with_matches`, or search the other files one by one."
        )
    if event["tool_name"] == "Read":
        for run, project in covering.items():
            with (run / workspace.READ_LOG).open("a", encoding="utf-8", errors="replace") as log:
                log.write(path.relative_to(project).as_posix() + "\n")
    return "allow", "File of the audited project."


def judge_write(event: Event) -> Judgement:
    """The session may write one file without a question: the draft of the report."""
    path = requested_path(event)
    if path.name == workspace.REPORT and path.parent in open_audits():
        return "allow", "Draft of the audit report."
    return None


def main() -> None:
    event = json.load(sys.stdin)
    judgement: Judgement = None
    if event["tool_name"] == "Write":
        judgement = judge_write(event)
    elif event.get("agent_type") in AGENTS:
        judgement = judge_read(event)
    if judgement:
        decision, reason = judgement
        output = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
        print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
