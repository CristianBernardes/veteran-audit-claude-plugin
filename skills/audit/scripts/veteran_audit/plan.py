"""Decides what each auditor reads, so that no auditor spends tokens looking for files."""

from __future__ import annotations

import json
import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from veteran_audit import answers, guidance
from veteran_audit.adapters import ADAPTERS, Adapter
from veteran_audit.contracts import Assignment, Finding, Inventory, ListedFile, Plan, Source
from veteran_audit.groups import GROUPS
from veteran_audit.inventory import is_test

SKILL = Path(__file__).resolve().parent.parent.parent
CHECKLISTS = SKILL / "checklists"
INSTRUCTIONS = SKILL / "instructions"
DEPTHS = {
    "quick": {"files": 15, "lines": 2500, "batches": 1},
    "standard": {"files": 25, "lines": 4000, "batches": 1},
    "deep": {"files": 25, "lines": 4000, "batches": 4},
}
# A model with little context reads the same code in more and shorter assignments.
SMALL = {"files": 8, "lines": 1000}
LONG_FILE_LINES = 1000
QUICK_SAMPLE = 5
OLDER_LANGUAGES = {
    "ABAP", "Ada", "COBOL", "Fortran", "Informix 4GL", "JCL", "Pascal", "PL/I", "Progress", "REXX", "RPG", "xBase",
}  # fmt: skip
# These groups look for costly mistakes; the others look at how the code is built.
SENSITIVE_FIRST = {"security", "robustness"}
CONFIDENCE_FEATURES = ["manifests", "ci", "documentation", "decisions", "style_config"]


@dataclass(frozen=True)
class PlanOptions:
    depth: str = "standard"
    only: list[str] | None = None
    partner_does_security: bool = False
    excluded: frozenset[str] = frozenset()
    adapter: Adapter = ADAPTERS["any"]
    small: bool = False


def busiest_first(source: Source) -> tuple[int, str]:
    return -(source["changes"] + 1) * source["lines"], source["path"]


def sensitive_first(source: Source) -> tuple[bool, int, str]:
    return not source["sensitive"], *busiest_first(source)


def files_for(group: str, inventory: Inventory, excluded: Collection[str]) -> Sequence[ListedFile]:
    """Every file the group could read, in the order of importance."""
    sources = [source for source in inventory["sources"] if source["path"] not in excluded]
    if group == "confidence":
        described: list[ListedFile] = [
            {"path": path, "lines": 0} for path in feature_examples(inventory) if path not in excluded
        ]
        return [*described, *sorted(filter(lambda source: is_test(source["path"]), sources), key=busiest_first)]
    program = [source for source in sources if not is_test(source["path"])]
    if group in SENSITIVE_FIRST:
        program.sort(key=sensitive_first)
    else:
        program.sort(key=busiest_first)
    return program


def main_files(groups: list[str], inventory: Inventory, excluded: Collection[str]) -> Sequence[ListedFile]:
    """What the only auditor of the quick depth reads: the riskiest code and a sample of tests and documents."""
    sample = files_for("confidence", inventory, excluded)[:QUICK_SAMPLE] if "confidence" in groups else []
    return [*sample, *files_for("security", inventory, excluded)]


def feature_examples(inventory: Inventory) -> list[str]:
    paths = [path for name in CONFIDENCE_FEATURES for path in inventory["features"][name]["examples"]]
    return list(dict.fromkeys(paths))


def split_batches(files: Sequence[ListedFile], limits: dict[str, int]) -> list[list[ListedFile]]:
    """Fill each batch up to the limits. A long file counts only as the part that is worth reading."""
    batches: list[list[ListedFile]] = []
    batch: list[ListedFile] = []
    lines = 0
    for source in files:
        cost = min(source["lines"], LONG_FILE_LINES)
        if batch and (len(batch) == limits["files"] or lines + cost > limits["lines"]):
            batches.append(batch)
            batch, lines = [], 0
            if len(batches) == limits["batches"]:
                return batches
        batch.append(source)
        lines += cost
    return batches + [batch] if batch else batches


def choose_groups(options: PlanOptions) -> list[str]:
    groups = options.only or list(GROUPS)
    return [group for group in groups if not (group == "security" and options.partner_does_security)]


def limits_for(options: PlanOptions) -> dict[str, int]:
    """How much one auditor reads. The small version covers the same number of lines in more batches."""
    limits = DEPTHS[options.depth]
    if not options.small:
        return limits
    return {**SMALL, "batches": math.ceil(limits["batches"] * limits["lines"] / SMALL["lines"])}


def read_text(folder: Path, name: str) -> str:
    return (folder / f"{name}.md").read_text(encoding="utf-8").strip()


def delivery(run: Path, name: str, adapter: Adapter) -> str:
    """How the agent hands its answer over. Hooks take it from the message; the others write a file."""
    if adapter.has_hooks:
        return "Answer only with the JSON, with no text around it."
    return (
        f"1. Write the JSON to `{answers.path_for(run, name)}`.\n"
        f"2. Run `{guidance.command('check', run, name)}`.\n"
        "3. If it prints `error` or `rejected`, open the project's file again, correct the JSON and repeat. "
        "Remove what you cannot prove.\n"
        "4. When it prints `saved`, follow its `next`."
    )


def write_assignment(run: Path, name: str, instructions: str, body: str, adapter: Adapter) -> Path:
    """One file with everything an agent needs, so that its prompt is a single line."""
    path = run / "assignments" / f"{name}.md"
    path.touch()
    text = (
        f"run: {run}\nassignment: {name}\n\n{read_text(INSTRUCTIONS, instructions)}\n\n"
        f"## Deliver\n\n{delivery(run, name, adapter)}\n\n{body}\n"
    )
    path.write_text(text, encoding="utf-8")
    return path


def reading_list(groups: list[str], inventory: Inventory, files: Sequence[ListedFile]) -> str:
    names = [*groups, "legacy"] if OLDER_LANGUAGES.intersection(inventory["languages"]) else groups
    checklists = "\n\n".join(read_text(CHECKLISTS, name) for name in names)
    listing = "\n".join(describe(source) for source in files)
    return (
        f"# What to look for\n\n{checklists}\n\n"
        f"# Files, most important first\n\nThe project is in `{inventory['path']}`.\n\n{listing}"
    )


def write_review(run: Path, project: str, findings: list[Finding], pairs: list[list[str]], adapter: Adapter) -> Path:
    """The verifier's assignment, with the findings it must try to refute."""
    material = json.dumps({"findings": findings, "possible_duplicates": pairs}, indent=1, ensure_ascii=False)
    body = f"# Findings\n\nThe project is in `{project}`.\n\n```json\n{material}\n```"
    return write_assignment(run, answers.VERIFIER, "verifier", body, adapter)


def describe(source: ListedFile) -> str:
    if source["lines"] > LONG_FILE_LINES:
        return f"- {source['path']} ({source['lines']} lines: search it, then read only the parts that matter)"
    return f"- {source['path']}"


def make_plan(run: Path, inventory: Inventory, options: PlanOptions) -> Plan:
    """Write one assignment per auditor and return what the session needs to start them."""
    groups = choose_groups(options)
    limits = limits_for(options)
    models = options.adapter.models
    assignments: list[Assignment] = []
    planned: set[str] = set()

    def assign(name: str, covered_groups: list[str], level: str, files: Sequence[ListedFile]) -> None:
        body = reading_list(covered_groups, inventory, files)
        path = write_assignment(run, name, "auditor", body, options.adapter)
        pillars = [pillar for group in covered_groups for pillar in GROUPS[group]["pillars"]]
        planned.update(source["path"] for source in files)
        assignment = Assignment(name=name, file=str(path), pillars=pillars)
        if models:
            assignment["model"] = models[level]
        else:
            assignment["level"] = level
        assignments.append(assignment)

    def assign_batches(name: str, covered_groups: list[str], level: str, files: Sequence[ListedFile]) -> None:
        batches = split_batches(files, limits)
        for number, batch in enumerate(batches, start=1):
            assign(name if len(batches) == 1 else f"{name}-{number}", covered_groups, level, batch)

    if options.depth == "quick" and groups:
        assign_batches("general", groups, "medium", main_files(groups, inventory, options.excluded))
    else:
        for group in groups:
            files = files_for(group, inventory, options.excluded)
            assign_batches(group, [group], GROUPS[group]["level"], files)
    if options.depth == "deep" and "architecture" in groups:
        overview = files_for("architecture", inventory, options.excluded)[: limits["files"]]
        assign("overview", ["architecture"], "strongest", overview)
    return {"assignments": assignments, "files_planned": len(planned)}
