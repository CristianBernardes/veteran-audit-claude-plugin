#!/usr/bin/env python3
"""Claude Code hook: saves each agent's answer to the audit folder, so the session never rewrites it.

An answer arrives in one of two ways: through the SubagentHandback tool, before it is delivered,
or as the agent's last message, when it stops.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from veteran_audit import answers
from veteran_audit.agents import AGENTS, VERIFIER
from veteran_audit.errors import AuditError

Event = dict[str, Any]


def save_answer(text: str, agent: str) -> str:
    """Save the answer and return a receipt."""
    required = answers.required_list(answers.VERIFIER if agent == VERIFIER else "")
    run, answer = answers.read(text, required)
    name = answers.VERIFIER if agent == VERIFIER else str(answer.get("assignment"))
    path = answers.save(run, name, answer)
    return f"Saved {len(answer[required])} items to {path.name}."


def on_handback(event: Event) -> dict[str, Any]:
    """Check the answer before delivery, and deliver only a receipt to save the session's tokens."""
    try:
        receipt = save_answer(event["tool_input"].get("message", ""), event["agent_type"])
    except AuditError as error:
        decision: dict[str, Any] = {"permissionDecision": "deny", "permissionDecisionReason": str(error)}
    else:
        decision = {"permissionDecision": "allow", "updatedInput": {**event["tool_input"], "message": receipt}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", **decision}}


def on_stop(event: Event) -> dict[str, Any] | None:
    """Save an answer that came as the last message. Ask for a correction only once."""
    text = event.get("last_assistant_message") or ""
    if "{" not in text:
        return None  # It was already handed back, or the agent failed and the audit will report the gap.
    try:
        save_answer(text, event["agent_type"])
    except AuditError as error:
        return None if event.get("stop_hook_active") else {"decision": "block", "reason": str(error)}
    return None


def main() -> None:
    event = json.load(sys.stdin)
    if event.get("agent_type") not in AGENTS:
        return
    handlers = {"PreToolUse": on_handback, "SubagentStop": on_stop}
    reply = handlers[event["hook_event_name"]](event)
    if reply:
        print(json.dumps(reply))


if __name__ == "__main__":
    main()
