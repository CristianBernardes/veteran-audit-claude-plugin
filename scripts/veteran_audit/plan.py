"""Decides what each auditor reads, so that no auditor spends tokens looking for files."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from veteran_audit.groups import GROUPS
from veteran_audit.inventory import is_test

CHECKLISTS = Path(__file__).resolve().parent.parent.parent / "checklists"
DEPTHS = {
    "quick": {"files": 15, "lines": 2500, "batches": 1},
    "standard": {"files": 25, "lines": 4000, "batches": 1},
    "deep": {"files": 25, "lines": 4000, "batches": 4},
}
LONG_FILE_LINES = 1000
# These groups look for costly mistakes; the others look at how the code is built.
SENSITIVE_FIRST = {"security", "robustness"}
CONFIDENCE_FEATURES = ["manifests", "ci", "documentation", "decisions", "style_config"]


@dataclass(frozen=True)
class PlanOptions:
    depth: str = "standard"
    only: Optional[list] = None
    partner_does_security: bool = False
    excluded: set = field(default_factory=set)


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


def write_assignment(run, name, groups, project, files):
    checklists = "\n\n".join((CHECKLISTS / f"{group}.md").read_text(encoding="utf-8").strip() for group in groups)
    listing = "\n".join(describe(source) for source in files)
    text = (
        f"run: {run}\nassignment: {name}\nproject: {project}\n\n"
        f"# What to look for\n\n{checklists}\n\n"
        f"# Files, most important first\n\nPaths are relative to the project.\n\n{listing}\n"
    )
    path = run / "assignments" / f"{name}.md"
    path.write_text(text, encoding="utf-8", errors="replace")
    return path


def describe(source):
    if source["lines"] > LONG_FILE_LINES:
        return f"- {source['path']} ({source['lines']} lines: search it, then read only the parts that matter)"
    return f"- {source['path']}"


def make_plan(run, inventory, options):
    """Write one assignment per auditor and return what the session needs to start them."""
    groups = choose_groups(options)
    limits = DEPTHS[options.depth]
    assignments, planned = [], set()

    def assign(name, covered_groups, model, files):
        path = write_assignment(run, name, covered_groups, inventory["path"], files)
        planned.update(source["path"] for source in files)
        assignments.append({"name": name, "model": model, "file": str(path)})

    if options.depth == "quick" and groups:
        main_files = files_for("security", inventory, options.excluded)
        for files in split_batches(main_files, limits):
            assign("general", groups, "sonnet", files)
        return {"assignments": assignments, "files_planned": len(planned)}

    for group in groups:
        batches = split_batches(files_for(group, inventory, options.excluded), limits)
        for number, files in enumerate(batches, start=1):
            name = group if len(batches) == 1 else f"{group}-{number}"
            assign(name, [group], GROUPS[group]["model"], files)
    if options.depth == "deep" and "architecture" in groups:
        overview = files_for("architecture", inventory, options.excluded)[: limits["files"]]
        assign("overview", ["architecture"], "fable", overview)
    return {"assignments": assignments, "files_planned": len(planned)}
