"""Tells an agent without our plugin what to do next, so that the order never depends on its memory.

Smaller models skip steps of a long page of instructions, but they follow the last thing they read.
"""

import sys
from pathlib import Path

from veteran_audit import answers, workspace
from veteran_audit.adapters import ADAPTERS
from veteran_audit.errors import AuditError

DRAFT = "draft.md"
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


def after_the_draft(run, step):
    """Save first and translate later, so that what the project receives is whole from the start."""
    if step == "finish":
        return (
            "The whole report is already written, in English. Before changing it, run "
            f"{command('save', run)}, with --create if the person allowed the folder. "
            "Never create a folder or write in the project yourself."
        )
    report = run / "report.md"
    if report.read_bytes() == (run / DRAFT).read_bytes():
        return (
            f"The report is safe. Now rewrite {report} in the person's language, keeping every finding and "
            f"every `file:line`, and run {command('save', run)} again. If they speak English, "
            f"run {command('close', run)} instead."
        )
    return f"Run {command('close', run)}"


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
    if step in ("finish", "save"):
        return after_the_draft(run, step)
    return f"Run {command(following_command(run, step), run)}"
