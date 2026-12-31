#!/usr/bin/env python3
"""The steps of an audit, in order. Each one prints JSON for the session.

audit.py start <folder or https URL> [--plugin <folder>] [--use-my-git]
audit.py plan <run> [--depth quick|standard|deep] [--only <group>...] [--small] [--partner]
audit.py scan <run>
audit.py check <run> <assignment>
audit.py merge <run> [--partner-results <file.jsonl>] [--allow-missing]
audit.py finish <run> [--allow-missing]
audit.py save <run> [--create]
audit.py close <run>
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from guard import READ_LOG, REPORT_DRAFT
from veteran_audit import (
    answers,
    draft,
    findings,
    guidance,
    inventory,
    plan,
    report,
    scanners,
    target,
    verdict,
    workspace,
)
from veteran_audit.adapters import ADAPTERS, detect, guide
from veteran_audit.errors import AuditError, existing_folder
from veteran_audit.groups import GROUPS
from veteran_audit.sources import load
from veteran_audit.tools import TOOLS

FINISHED = "finished.json"
SAVED = "saved"


def start(arguments):
    """Prepare the target and describe it."""
    adapter = detect(arguments.plugin)
    is_remote = target.looks_remote(arguments.target)
    project = None if is_remote else existing_folder(arguments.target)
    run = workspace.create()
    try:
        name = None
        if is_remote:
            project = run / "repository"
            target.fetch(arguments.target, project, arguments.use_my_git)
            name = target.report_name(arguments.target)
        description = inventory.inspect(project)
        # The report of a downloaded repository stays with the person, not in the temporary copy.
        report_root = Path.cwd() if is_remote else project
        place = report.where(report_root, name)
        state = {
            "project": str(project),
            "report_root": str(report_root),
            "report_name": name,
            "adapter": adapter,
        }
        workspace.write_json(run / workspace.STATE, state)
        workspace.write_json(run / "inventory.json", description)
    except BaseException:
        workspace.close(run)
        raise
    summary = {key: value for key, value in description.items() if key not in ("sources", "features", "project_files")}
    counts = {name: feature["count"] for name, feature in description["features"].items()}
    return {"run": str(run), **summary, "features": counts, "report": place, "guide": guide(adapter)}


def make_plan(arguments):
    """Look for secrets first, so that no auditor reads a file that has one, then assign the files."""
    run = workspace.find(arguments.run)
    description = workspace.read_json(run / "inventory.json")
    project = Path(description["path"])
    secret_scan = scanners.run_scanner("gitleaks", project, run / "scans")
    secret_files = set()
    if secret_scan["status"] == "done":
        found = load(run / "scans" / "gitleaks.sarif")
        secret_files = {findings.locate(project, item["file"]) for item in found} - {None}
    adapter = workspace.read_json(run / workspace.STATE)["adapter"]
    options = plan.PlanOptions(
        depth=arguments.depth,
        only=arguments.only,
        partner_does_security=arguments.partner,
        excluded=secret_files,
        adapter=adapter,
        small=arguments.small,
    )
    result = plan.make_plan(run, description, options)
    coverage = {
        "depth": arguments.depth,
        "source_files": description["source_files"],
        "files_planned": result["files_planned"],
        "files_with_secrets_not_read": sorted(secret_files),
        "scanners": [secret_scan],
        "reading_limits": "enforced" if ADAPTERS[adapter]["has_hooks"] else "only_requested",
    }
    workspace.write_json(run / "plan.json", {**result, "coverage": coverage})
    return {**result, "coverage": coverage, "next": guidance.next_step(run, "plan")}


def scan(arguments):
    """Run the slower scanners, while the auditors read."""
    run = workspace.find(arguments.run)
    project = Path(workspace.read_json(run / "inventory.json")["path"])
    names = [name for name in TOOLS if name != "gitleaks"]
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda name: scanners.run_scanner(name, project, run / "scans"), names))
    workspace.write_json(run / "scan.json", results)
    return {"scanners": results, "next": guidance.next_step(run, "scan")}


def check(arguments):
    """Validate the answer that an agent wrote, so that it can correct itself while it remembers the code."""
    run = workspace.find(arguments.run)
    path = answers.path_for(run, arguments.assignment)
    if not path.is_file():
        raise AuditError("invalid_answer", f"Write your JSON to {path} first.")
    _, answer = answers.read(
        path.read_text(encoding="utf-8-sig", errors="replace"), answers.required_list(arguments.assignment)
    )
    answers.save(run, arguments.assignment, answer)
    if arguments.assignment != answers.VERIFIER:
        description = workspace.read_json(run / "inventory.json")
        rejected = findings.consolidate(description["path"], [path], set(description["project_files"]))["rejected"]
        if rejected:
            return {"rejected": [{key: item[key] for key in ("position", "reason")} for item in rejected]}
    return {"saved": path.name, "next": guidance.next_step(run, "check")}


def merge(arguments):
    """Join every source and prepare the serious findings for the verifier."""
    run = workspace.find(arguments.run)
    guidance.require_answers(guidance.missing_answers(run), arguments.allow_missing)
    description = workspace.read_json(run / "inventory.json")
    paths = sorted((run / "findings").glob("*.json")) + sorted((run / "scans").glob("*.sarif"))
    if arguments.partner_results:
        paths.append(Path(arguments.partner_results))
    merged = findings.consolidate(description["path"], paths, set(description["project_files"]))
    review = verdict.to_verify(merged["findings"], merged["possible_duplicates"])
    workspace.write_json(run / "merged.json", merged)
    adapter = workspace.read_json(run / workspace.STATE)["adapter"]
    verify_file = plan.write_review(run, description["path"], review, merged["possible_duplicates"], adapter)
    return {
        "totals": merged["totals"],
        "to_verify": len(review),
        "verify_file": str(verify_file),
        "missing_answers": guidance.missing_answers(run),
        "rejected": merged["rejected"],
        "next": guidance.next_step(run, "merge", len(review)),
    }


def count_files_read(run):
    """Files of the project that some agent really opened, as recorded by the hook. None without the hook."""
    if not ADAPTERS[workspace.read_json(run / workspace.STATE)["adapter"]]["has_hooks"]:
        return None
    log = run / READ_LOG
    return len(set(log.read_text(encoding="utf-8").splitlines())) if log.is_file() else 0


def finish(arguments):
    """Apply the verdicts and give the session everything the report needs."""
    run = workspace.find(arguments.run)
    description = workspace.read_json(run / "inventory.json")
    planned = workspace.read_json(run / "plan.json")
    merged = workspace.read_json(run / "merged.json")
    verdict_file = run / "verdict.json"
    if verdict.to_verify(merged["findings"], merged["possible_duplicates"]) and not verdict_file.is_file():
        guidance.require_answers([answers.VERIFIER], arguments.allow_missing)
    answer = workspace.read_json(verdict_file) if verdict_file.is_file() else {}
    remaining, refuted = verdict.apply(merged["findings"], answer)
    coverage = planned["coverage"]
    if (run / "scan.json").is_file():
        coverage["scanners"] += workspace.read_json(run / "scan.json")
    given = [workspace.read_json(path) for path in sorted((run / "findings").glob("*.json"))]
    workspace.write_json(run / FINISHED, {"findings": remaining})
    result = {
        "commit": description["commit"],
        "findings": remaining,
        "refuted": len(refuted),
        "rejected": len(merged["rejected"]),
        "pillars": findings.rate_pillars(given, remaining),
        "strengths": findings.collect_notes(given, description["path"], "strengths"),
        "set_aside": findings.collect_notes(given, description["path"], "set_aside"),
        "coverage": {**coverage, "files_read": count_files_read(run), "missing_answers": guidance.missing_answers(run)},
        "write_report_to": str(run / REPORT_DRAFT),
        "next": guidance.next_step(run, "finish"),
    }
    if result["next"]:
        text = draft.build(result, workspace.read_json(run / workspace.STATE)["report_root"])
        for name in (guidance.DRAFT, REPORT_DRAFT):
            (run / name).write_text(text, encoding="utf-8")
    return result


def save(arguments):
    run = workspace.find(arguments.run)
    state = workspace.read_json(run / workspace.STATE)
    if not (run / REPORT_DRAFT).is_file():
        raise AuditError("step_missing", f"Write the report to {run / REPORT_DRAFT} first, then repeat this step.")
    report.require_findings(run / REPORT_DRAFT, workspace.read_json(run / FINISHED)["findings"])
    saved = report.save(state["report_root"], run / REPORT_DRAFT, state["report_name"], arguments.create)
    (run / SAVED).touch()
    return {**saved, "next": guidance.next_step(run, "save")}


def close(arguments):
    run = workspace.find(arguments.run)
    if (run / FINISHED).is_file() and not (run / SAVED).is_file() and not arguments.discard:
        raise AuditError(
            "report_not_saved",
            "Closing now would delete the report. Run `save` first. Only if the person refused the folder, "
            "show them the report and repeat this step with --discard.",
        )
    return workspace.close(run)


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def add_step(name, action, first_argument="run"):
        step = commands.add_parser(name)
        step.add_argument(first_argument)
        step.set_defaults(action=action)
        return step

    starting = add_step("start", start, "target")
    starting.add_argument("--plugin", default="", help="filled in by Claude Code when it runs our plugin")
    starting.add_argument("--use-my-git", action="store_true", help="use your Git settings and credential")
    planning = add_step("plan", make_plan)
    planning.add_argument("--depth", default="standard", choices=list(plan.DEPTHS))
    planning.add_argument("--only", nargs="+", choices=list(GROUPS))
    planning.add_argument("--small", action="store_true", help="shorter assignments, for a model with little context")
    planning.add_argument("--partner", action="store_true", help="claude-security covers the security group")
    add_step("scan", scan)
    add_step("check", check).add_argument("assignment")
    merging = add_step("merge", merge)
    merging.add_argument("--partner-results")
    for step in (merging, add_step("finish", finish)):
        step.add_argument("--allow-missing", action="store_true", help="go on without the answers that failed twice")
    add_step("save", save).add_argument("--create", action="store_true", help="needs the person's yes")
    add_step("close", close).add_argument("--discard", action="store_true", help="close without a saved report")
    return parser.parse_args()


def main():
    if sys.version_info < (3, 9):  # noqa: UP036 - the person may run an older Python
        sys.exit("Veteran Audit needs Python 3.9 or later.")
    arguments = parse_arguments()
    try:
        result = arguments.action(arguments)
    except AuditError as error:
        # ASCII output, so a Windows console with a legacy code page cannot fail on it.
        print(json.dumps({"error": error.code, "message": str(error)}))
        sys.exit(2)
    print(json.dumps({key: value for key, value in result.items() if key != "next" or value}, separators=(",", ":")))


if __name__ == "__main__":
    main()
