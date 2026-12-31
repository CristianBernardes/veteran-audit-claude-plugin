#!/usr/bin/env python3
"""Hook: saves each agent's answer to the audit folder, so the session never rewrites it.

An answer arrives in one of two ways: through the SubagentHandback tool, before it is delivered,
or as the agent's last message, when it stops.
"""

import json
import re
import sys

from veteran_audit import workspace
from veteran_audit.errors import AuditError

AGENTS = ("veteran-audit:auditor", "veteran-audit:verifier")
REQUIRED_LISTS = {"veteran-audit:auditor": "findings", "veteran-audit:verifier": "verdicts"}


def read_answer(text, agent):
    """Return the audit folder and the answer, or raise with what the agent must fix."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise AuditError("invalid_answer", "Your answer must be the JSON object described in your instructions.")
    try:
        answer = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        raise AuditError("invalid_answer", f"Your answer is not valid JSON: {error}. Send only the JSON.") from None
    required = REQUIRED_LISTS[agent]
    if not isinstance(answer.get(required), list):
        raise AuditError("invalid_answer", f"Your answer needs the list `{required}`, even if it is empty.")
    try:
        run = workspace.find(str(answer.get("run")))
    except AuditError:
        raise AuditError("invalid_answer", "`run` must be the exact path from your assignment.") from None
    return run, answer


def save_answer(run, answer, agent):
    if agent == "veteran-audit:verifier":
        path = run / "verdict.json"
    else:
        name = str(answer.get("assignment"))
        if not re.fullmatch(r"[a-z0-9-]+", name) or not (run / "assignments" / f"{name}.md").is_file():
            raise AuditError("invalid_answer", "`assignment` must be the exact name from your assignment.")
        path = run / "findings" / f"{name}.json"
    workspace.write_json(path, answer)
    return path


def on_handback(event):
    """Check the answer before delivery, and deliver only a receipt to save the session's tokens."""
    agent = event["agent_type"]
    try:
        run, answer = read_answer(event["tool_input"].get("message", ""), agent)
        path = save_answer(run, answer, agent)
    except AuditError as error:
        decision = {"permissionDecision": "deny", "permissionDecisionReason": str(error)}
    else:
        receipt = f"Saved {len(answer[REQUIRED_LISTS[agent]])} items to {path.name}."
        decision = {"permissionDecision": "allow", "updatedInput": {**event["tool_input"], "message": receipt}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", **decision}}


def on_stop(event):
    """Save an answer that came as the last message. Ask for a correction only once."""
    text = event.get("last_assistant_message") or ""
    if "{" not in text:
        return None  # It was already handed back, or the agent failed and the audit will report the gap.
    try:
        save_answer(*read_answer(text, event["agent_type"]), event["agent_type"])
    except AuditError as error:
        return None if event.get("stop_hook_active") else {"decision": "block", "reason": str(error)}
    return None


def main():
    event = json.load(sys.stdin)
    if event.get("agent_type") not in AGENTS:
        return
    handlers = {"PreToolUse": on_handback, "SubagentStop": on_stop}
    reply = handlers[event["hook_event_name"]](event)
    if reply:
        print(json.dumps(reply))


if __name__ == "__main__":
    main()
