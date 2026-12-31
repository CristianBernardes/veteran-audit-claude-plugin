#!/usr/bin/env python3
"""Claude Code hook: keeps our agents inside the audited project, and records what they read.

Text in the project may try to make an agent read something else, such as a private key.
The hook decides by the path alone, so no text can talk it out of the rule.
"""

from __future__ import annotations

import json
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


def files_with_secrets(run: Path) -> set[str]:
    plan = run / workspace.PLAN
    return set(workspace.read_json(plan)["coverage"]["files_with_secrets_not_read"]) if plan.is_file() else set()


def judge_read(event: Event) -> Judgement:
    """Return the decision and its reason, or None to leave it to the person's own settings."""
    audits = open_audits()
    if not audits:
        return None
    path = requested_path(event)
    for run, project in audits.items():
        if path.parent == run / "assignments":
            return "allow", "Instructions of the audit."
        if path.is_relative_to(project):
            relative = path.relative_to(project).as_posix()
            if relative in files_with_secrets(run):
                return "deny", "This file holds a secret, so no agent reads it. Go on without it."
            if event["tool_name"] == "Read":
                with (run / workspace.READ_LOG).open("a", encoding="utf-8", errors="replace") as log:
                    log.write(relative + "\n")
            return "allow", "File of the audited project."
    return "deny", "Outside the audited project. Stay inside it."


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
