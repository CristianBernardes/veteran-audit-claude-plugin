#!/usr/bin/env python3
"""The steps of an audit, in order. Each one prints JSON for the session.

audit.py start <folder or https URL> [--plugin <folder>] [--use-my-git]
audit.py plan <run> [--depth quick|standard|deep] [--only <group>...] [--small] [--partner]
audit.py scan <run>
audit.py check <run> <assignment>
audit.py merge <run> [--partner-results <file.jsonl>] [--allow-missing]
audit.py finish <run> [--allow-missing]
audit.py save <run> [--create]
audit.py close <run> [--discard]
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Callable

from veteran_audit import steps, workspace
from veteran_audit.errors import AuditError
from veteran_audit.groups import GROUPS
from veteran_audit.plan import DEPTHS


def parse_arguments() -> dict[str, Any]:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)

    def add_step(name: str, action: Callable[..., steps.Reply]) -> argparse.ArgumentParser:
        step = commands.add_parser(name)
        step.set_defaults(action=action)
        return step

    def add_step_of_run(name: str, action: Callable[..., steps.Reply]) -> argparse.ArgumentParser:
        step = add_step(name, action)
        step.add_argument("run", type=workspace.find)
        return step

    starting = add_step("start", steps.start)
    starting.add_argument("address", help="a folder or an https URL")
    starting.add_argument("--plugin", default="", help="filled in by Claude Code when it runs our plugin")
    starting.add_argument("--use-my-git", action="store_true", help="use your Git settings and credential")
    planning = add_step_of_run("plan", steps.make_plan)
    planning.add_argument("--depth", default="standard", choices=list(DEPTHS))
    planning.add_argument("--only", nargs="+", choices=list(GROUPS))
    planning.add_argument("--small", action="store_true", help="shorter assignments, for a model with little context")
    planning.add_argument("--partner", action="store_true", help="claude-security covers the security group")
    add_step_of_run("scan", steps.scan)
    add_step_of_run("check", steps.check).add_argument("assignment")
    merging = add_step_of_run("merge", steps.merge)
    merging.add_argument("--partner-results")
    for step in (merging, add_step_of_run("finish", steps.finish)):
        step.add_argument("--allow-missing", action="store_true", help="go on without the answers that failed twice")
    add_step_of_run("save", steps.save).add_argument("--create", action="store_true", help="needs the person's yes")
    closing = add_step_of_run("close", steps.close)
    closing.add_argument("--discard", action="store_true", help="close without a saved report")
    return vars(parser.parse_args())


def main() -> None:
    if sys.version_info < (3, 9):  # noqa: UP036 - the person may run an older Python
        sys.exit("Veteran Audit needs Python 3.9 or later.")
    try:
        options = parse_arguments()
        action = options.pop("action")
        result = action(**options)
    except AuditError as error:
        # ASCII output, so a Windows console with a legacy code page cannot fail on it.
        print(json.dumps({"error": error.code, "message": str(error)}))
        sys.exit(2)
    print(json.dumps({key: value for key, value in result.items() if key != "next" or value}, separators=(",", ":")))


if __name__ == "__main__":
    main()
