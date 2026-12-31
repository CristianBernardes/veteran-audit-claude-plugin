"""Tells an agent without our plugin what to do next, so that the order never depends on its memory.

Smaller models skip steps of a long page of instructions, but they follow the last thing they read.
"""

import sys
from pathlib import Path

from veteran_audit import answers, workspace
from veteran_audit.adapters import ADAPTERS
from veteran_audit.errors import AuditError

AUDIT = Path(__file__).resolve().parent.parent / "audit.py"


def command(step, run, *rest):
    # The interpreter that runs now exists on this machine, whatever its name.
    return " ".join([f'"{sys.executable}" "{AUDIT}" {step} "{run}"', *rest])


def assignment_names(run):
    return [assignment["name"] for assignment in workspace.read_json(run / "plan.json")["assignments"]]


def missing_answers(run):
    return [name for name in assignment_names(run) if not answers.path_for(run, name).is_file()]


def require_answers(names, allow_missing):
    """An audit without its readings would look finished and say nothing."""
    if names and not allow_missing:
        raise AuditError(
            "answers_missing",
            f"Not done yet: {', '.join(names)}. Do each one first: read its file in `assignments` and deliver its "
            "answer. Only for one that failed twice, repeat this step with --allow-missing.",
        )


def do_assignment(run, name):
    return f"Read the whole file {run / 'assignments' / name}.md and do exactly what it says. Do not skip it."


def next_reading(run, step, name):
    work = do_assignment(run, name)
    return work if step == "scan" else f"If you were started for this assignment alone, stop. Otherwise: {work}"


def write_report(run):
    return (
        "Write the whole report to `write_report_to`, never inside the project, with the sections of the step "
        f"Report. Then run {command('save', run)}, with --create if the person allowed the folder, "
        f"and at last {command('close', run)}"
    )


def following_command(run, step):
    if step == "plan":
        return "scan"
    return "finish" if (run / "merged.json").is_file() else "merge"


def next_step(run, step, to_verify=0):
    """The instruction that follows `step`, or None for an agent that has our plugin."""
    if ADAPTERS[workspace.read_json(run / workspace.STATE)["adapter"]]["has_hooks"]:
        return None
    missing = missing_answers(run)
    if step in ("scan", "check") and missing:
        return next_reading(run, step, missing[0])
    if step == "merge" and to_verify:
        return do_assignment(run, answers.VERIFIER)
    if step == "finish":
        return write_report(run)
    return f"Run {command(following_command(run, step), run)}"
