"""Decides what each auditor reads, so that no auditor spends tokens looking for files."""

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from veteran_audit import answers
from veteran_audit.adapters import ADAPTERS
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
OLDER_LANGUAGES = {
    "ABAP", "Ada", "COBOL", "Fortran", "Informix 4GL", "JCL", "Pascal", "PL/I", "Progress", "REXX", "RPG", "xBase",
}  # fmt: skip
# These groups look for costly mistakes; the others look at how the code is built.
SENSITIVE_FIRST = {"security", "robustness"}
CONFIDENCE_FEATURES = ["manifests", "ci", "documentation", "decisions", "style_config"]


@dataclass(frozen=True)
class PlanOptions:
    depth: str = "standard"
    only: Optional[list] = None
    partner_does_security: bool = False
    excluded: set = field(default_factory=set)
    adapter: str = "any"
    small: bool = False


def busiest_first(source):
    return -(source["changes"] + 1) * source["lines"], source["path"]


def sensitive_first(source):
    return not source["sensitive"], *busiest_first(source)


def files_for(group, inventory, excluded):
    """Every file the group could read, in the order of importance."""
    sources = [source for source in inventory["sources"] if source["path"] not in excluded]
    if group == "confidence":
        described = [{"path": path, "lines": 0} for path in feature_examples(inventory) if path not in excluded]
        return described + sorted(filter(lambda source: is_test(source["path"]), sources), key=busiest_first)
    order = sensitive_first if group in SENSITIVE_FIRST else busiest_first
    return sorted((source for source in sources if not is_test(source["path"])), key=order)


def feature_examples(inventory):
    paths = [path for name in CONFIDENCE_FEATURES for path in inventory["features"][name]["examples"]]
    return list(dict.fromkeys(paths))


def split_batches(files, limits):
    """Fill each batch up to the limits. A long file counts only as the part that is worth reading."""
    batches, batch, lines = [], [], 0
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


def choose_groups(options):
    groups = options.only or list(GROUPS)
    return [group for group in groups if not (group == "security" and options.partner_does_security)]


def limits_for(options):
    """How much one auditor reads. The small version covers the same number of lines in more batches."""
    limits = DEPTHS[options.depth]
    if not options.small:
        return limits
    return {**SMALL, "batches": limits["batches"] * limits["lines"] // SMALL["lines"]}


def read_text(folder, name):
    return (folder / f"{name}.md").read_text(encoding="utf-8").strip()


def delivery(run, name, adapter):
    """How the agent hands its answer over. Hooks take it from the message; the others write a file."""
    if ADAPTERS[adapter]["has_hooks"]:
        return "Answer only with the JSON, with no text around it."
    check = Path(__file__).resolve().parent.parent / "audit.py"
    # The interpreter that runs now exists on this machine, whatever its name.
    return (
        f"1. Write the JSON to `{answers.path_for(run, name)}`.\n"
        f'2. Run `"{sys.executable}" "{check}" check "{run}" {name}`.\n'
        "3. If it prints `error` or `rejected`, open the project's file again, correct the JSON and repeat. "
        "Remove what you cannot prove.\n"
        "4. When it prints `saved`, stop. Your last message is only `done`."
    )


def write_assignment(run, name, instructions, body, adapter):
    """One file with everything an agent needs, so that its prompt is a single line."""
    path = run / "assignments" / f"{name}.md"
    path.touch()
    text = (
        f"run: {run}\nassignment: {name}\n\n{read_text(INSTRUCTIONS, instructions)}\n\n"
        f"## Deliver\n\n{delivery(run, name, adapter)}\n\n{body}\n"
    )
    path.write_text(text, encoding="utf-8", errors="replace")
    return path


def reading_list(groups, inventory, files):
    names = [*groups, "legacy"] if OLDER_LANGUAGES.intersection(inventory["languages"]) else groups
    checklists = "\n\n".join(read_text(CHECKLISTS, name) for name in names)
    listing = "\n".join(describe(source) for source in files)
    return (
        f"# What to look for\n\n{checklists}\n\n"
        f"# Files, most important first\n\nThe project is in `{inventory['path']}`.\n\n{listing}"
    )


def write_review(run, project, findings, pairs, adapter):
    """The verifier's assignment, with the findings it must try to refute."""
    material = json.dumps({"findings": findings, "possible_duplicates": pairs}, indent=1, ensure_ascii=False)
    body = f"# Findings\n\nThe project is in `{project}`.\n\n```json\n{material}\n```"
    return write_assignment(run, answers.VERIFIER, "verifier", body, adapter)


def describe(source):
    if source["lines"] > LONG_FILE_LINES:
        return f"- {source['path']} ({source['lines']} lines: search it, then read only the parts that matter)"
    return f"- {source['path']}"


def make_plan(run, inventory, options):
    """Write one assignment per auditor and return what the session needs to start them."""
    groups = choose_groups(options)
    limits = limits_for(options)
    models = ADAPTERS[options.adapter]["models"]
    assignments, planned = [], set()

    def assign(name, covered_groups, level, files):
        body = reading_list(covered_groups, inventory, files)
        path = write_assignment(run, name, "auditor", body, options.adapter)
        planned.update(source["path"] for source in files)
        choice = {"model": models[level]} if models else {"level": level}
        assignments.append({"name": name, **choice, "file": str(path)})

    def assign_batches(name, covered_groups, level, files):
        batches = split_batches(files, limits)
        for number, batch in enumerate(batches, start=1):
            assign(name if len(batches) == 1 else f"{name}-{number}", covered_groups, level, batch)

    if options.depth == "quick" and groups:
        assign_batches("general", groups, "medium", files_for("security", inventory, options.excluded))
    else:
        for group in groups:
            files = files_for(group, inventory, options.excluded)
            assign_batches(group, [group], GROUPS[group]["level"], files)
    if options.depth == "deep" and "architecture" in groups:
        overview = files_for("architecture", inventory, options.excluded)[: limits["files"]]
        assign("overview", ["architecture"], "strongest", overview)
    return {"assignments": assignments, "files_planned": len(planned)}
