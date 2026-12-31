"""Tells an agent without our plugin what to do next, so that the order never depends on its memory.

Smaller models skip steps of a long page of instructions, but they follow the last thing they read.
"""

from __future__ import annotations

import sys
from pathlib import Path

from veteran_audit import adapters, answers, workspace

AUDIT = Path(__file__).resolve().parent.parent / "audit.py"


def command(step: str, run: Path, *rest: str) -> str:
    # The interpreter that runs now exists on this machine, whatever its name.
    return " ".join([f'"{sys.executable}" "{AUDIT}" {step} "{run}"', *rest])


def do_assignment(run: Path, name: str) -> str:
    return f"Read the whole file {run / 'assignments' / name}.md and do exactly what it says. Do not skip it."


def next_reading(run: Path, step: str, name: str) -> str:
    work = do_assignment(run, name)
    return work if step == "scan" else f"If you were started for this assignment alone, stop. Otherwise: {work}"


def save_the_draft(run: Path) -> str:
    """Save first and translate later, so that what the project receives is whole from the start."""
    return (
        "The whole report is already written, in English. Before changing it, run "
        f"{command('save', run)}, with --create if the person allowed the folder. "
        "Never create a folder or write in the project yourself."
    )


def translate_or_close(run: Path) -> str:
    report = run / workspace.REPORT
    if report.read_bytes() != (run / workspace.DRAFT).read_bytes():
        return f"Run {command('close', run)}"
    return (
        f"The report is safe. Now rewrite {report} in the person's language, keeping every finding and "
        f"every `file:line`, and run {command('save', run)} again. If they speak English, "
        f"run {command('close', run)} instead."
    )


def following_command(run: Path, step: str) -> str:
    if step == "plan":
        return "scan"
    return "finish" if (run / workspace.MERGED).is_file() else "merge"


def next_step(run: Path, step: str, to_verify: int = 0) -> str | None:
    """The instruction that follows `step`, or None for an agent that has our plugin."""
    if adapters.in_use(run).has_hooks:
        return None
    if step == "finish":
        return save_the_draft(run)
    if step == "save":
        return translate_or_close(run)
    if step == "merge" and to_verify:
        return do_assignment(run, answers.VERIFIER)
    missing = answers.missing(run) if step in ("scan", "check") else []
    return next_reading(run, step, missing[0]) if missing else f"Run {command(following_command(run, step), run)}"
