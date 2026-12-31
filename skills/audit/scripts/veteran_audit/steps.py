"""The steps of an audit. Each one receives its options and returns what the session needs to go on."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from veteran_audit import (
    adapters,
    answers,
    assessment,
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
from veteran_audit.contracts import Coverage, Finding, Inventory, Merged, Result, State
from veteran_audit.errors import AuditError, existing_folder
from veteran_audit.evidence import UNKNOWN_PILLAR, locate
from veteran_audit.groups import PILLARS
from veteran_audit.sources import load
from veteran_audit.tools import TOOLS

Reply = dict[str, Any]
SECRET_SCANNER = "gitleaks"  # noqa: S105 - the name of a program
TOO_LONG_TO_SHOW = ("sources", "features", "project_files")


def start(address: str, plugin: str, use_my_git: bool) -> Reply:
    """Prepare the target and describe it."""
    adapter = adapters.detect(plugin)
    is_remote = target.looks_remote(address)
    folder = None if is_remote else existing_folder(address)
    run = workspace.create()
    try:
        if folder is None:
            folder = run / "repository"
            target.fetch(address, folder, use_my_git)
        description = inventory.inspect(folder)
        state = State(
            project=str(folder),
            # The report of a downloaded repository stays with the person, not in the temporary copy.
            report_root=str(Path.cwd() if is_remote else folder),
            report_name=target.report_name(address) if is_remote else None,
            adapter=adapter,
        )
        place = report.where(state["report_root"], state["report_name"])
        workspace.write_json(run / workspace.STATE, state)
        workspace.write_json(run / workspace.INVENTORY, description)
    except BaseException:
        workspace.close(run)
        raise
    summary = {key: value for key, value in description.items() if key not in TOO_LONG_TO_SHOW}
    counts = {name: feature["count"] for name, feature in description["features"].items()}
    return {"run": str(run), **summary, "features": counts, "report": place, "guide": adapters.guide(adapter)}


def make_plan(run: Path, depth: str, only: list[str] | None, small: bool, partner: bool) -> Reply:
    """Look for secrets first, so that no auditor reads a file that has one, then assign the files."""
    description: Inventory = workspace.read_json(run / workspace.INVENTORY)
    project = Path(description["path"])
    secret_scan = scanners.run_scanner(SECRET_SCANNER, project, run / "scans")
    secret_files: set[str] = set()
    if secret_scan["status"] == "done":
        found = load(run / "scans" / f"{SECRET_SCANNER}.sarif")
        secret_files = {file for item in found if (file := locate(project, item["file"]))}
    adapter = adapters.in_use(run)
    options = plan.PlanOptions(
        adapter=adapter,
        depth=depth,
        only=only,
        partner_does_security=partner,
        excluded=frozenset(secret_files),
        small=small,
    )
    result = plan.make_plan(run, description, options)
    coverage = Coverage(
        depth=depth,
        source_files=description["source_files"],
        files_planned=result["files_planned"],
        files_with_secrets_not_read=sorted(secret_files),
        scanners=[secret_scan],
        reading_limits="enforced" if adapter.has_hooks else "only_requested",
        excluded_by_the_project=description["features"]["scanner_exclusions"]["examples"],
        left_out=description["skipped"],
        too_many_files=description["truncated"],
    )
    reply = {**result, "coverage": coverage}
    workspace.write_json(run / workspace.PLAN, reply)
    assignments = [{key: value for key, value in item.items() if key != "pillars"} for item in result["assignments"]]
    return {**reply, "assignments": assignments, "next": guidance.next_step(run, "plan")}


def scan(run: Path) -> Reply:
    """Run the slower scanners, while the auditors read."""
    description: Inventory = workspace.read_json(run / workspace.INVENTORY)
    project = Path(description["path"])
    names = [name for name in TOOLS if name != SECRET_SCANNER]
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda name: scanners.run_scanner(name, project, run / "scans"), names))
    workspace.write_json(run / workspace.SCAN, results)
    return {"scanners": results, "next": guidance.next_step(run, "scan")}


def check(run: Path, assignment: str) -> Reply:
    """Validate the answer that an agent wrote, so that it can correct itself while it remembers the code."""
    path = answers.path_for(run, assignment)
    if not path.is_file():
        raise answers.invalid(f"Write your JSON to {path} first.")
    _, answer = answers.read(answers.read_file(path), answers.required_list(assignment))
    answers.save(run, assignment, answer)
    rejected = [] if assignment == answers.VERIFIER else consolidate(run, [path])["rejected"]
    if not rejected:
        return {"saved": path.name, "next": guidance.next_step(run, "check")}
    reply: Reply = {"rejected": [{"position": item["position"], "reason": item["reason"]} for item in rejected]}
    if any(item["reason"] == UNKNOWN_PILLAR for item in rejected):
        reply["accepted_pillars"] = PILLARS
    return reply


def consolidate(run: Path, paths: list[Path]) -> Merged:
    description: Inventory = workspace.read_json(run / workspace.INVENTORY)
    return findings.consolidate(description["path"], paths, set(description["project_files"]))


def to_verify(run: Path, merged: Merged) -> tuple[list[Finding], list[list[str]]]:
    """What the verifier receives: the findings to refute and the pairs that may be one defect."""
    coverage: Coverage = workspace.read_json(run / workspace.PLAN)["coverage"]
    possible = merged["possible_duplicates"]
    review = verdict.to_verify(merged["findings"], possible, coverage["files_with_secrets_not_read"])
    return review, verdict.pairs_among(review, possible)


def merge(run: Path, partner_results: str | None, allow_missing: bool) -> Reply:
    """Join every source and prepare the serious findings for the verifier."""
    missing = answers.missing(run)
    answers.require(missing, allow_missing)
    paths = sorted((run / "findings").glob("*.json")) + sorted((run / "scans").glob("*.sarif"))
    if partner_results:
        paths.append(Path(partner_results))
    merged = consolidate(run, paths)
    workspace.write_json(run / workspace.MERGED, merged)
    review, pairs = to_verify(run, merged)
    project = workspace.read_state(run)["project"]
    verify_file = plan.write_review(run, project, review, pairs, adapters.in_use(run))
    return {
        "totals": merged["totals"],
        "to_verify": len(review),
        "verify_file": str(verify_file),
        "missing_answers": missing,
        "rejected": merged["rejected"],
        "next": guidance.next_step(run, "merge", len(review)),
    }


def count_files_read(run: Path) -> int | None:
    """Files of the project that some agent really opened, as recorded by the hook. None without the hook."""
    if not adapters.in_use(run).has_hooks:
        return None
    log = run / workspace.READ_LOG
    return len(set(log.read_text(encoding="utf-8").splitlines())) if log.is_file() else 0


def final_coverage(run: Path) -> Coverage:
    coverage: Coverage = workspace.read_json(run / workspace.PLAN)["coverage"]
    if (run / workspace.SCAN).is_file():
        coverage["scanners"] += workspace.read_json(run / workspace.SCAN)
    coverage["files_read"] = count_files_read(run)
    if adapters.in_use(run).has_hooks and not (run / workspace.READ_LOG).is_file():
        coverage["reading_limits"] = "only_requested"  # The hooks never ran, for example without `python3`.
    coverage["missing_answers"] = answers.missing(run)
    return coverage


def finish(run: Path, allow_missing: bool) -> Reply:
    """Apply the verdicts and give the session everything the report needs."""
    merged: Merged = workspace.read_json(run / workspace.MERGED)
    verdicts = answers.of_verifier(run)
    review, pairs = to_verify(run, merged)
    if review and not verdicts:
        answers.require([answers.VERIFIER], allow_missing)
    remaining, refuted = verdict.apply(merged["findings"], verdicts, review, pairs)
    given = answers.of_auditors(run)
    description: Inventory = workspace.read_json(run / workspace.INVENTORY)
    root, project_files = description["path"], set(description["project_files"])
    result = Result(
        commit=description["commit"],
        totals=findings.count_by_severity(remaining),
        findings=remaining,
        refuted=len(refuted),
        rejected=len(merged["rejected"]),
        pillars=assessment.rate_pillars(given, remaining),
        strengths=assessment.collect_notes(given, root, "strengths", project_files),
        set_aside=assessment.collect_notes(given, root, "set_aside", project_files),
        coverage=final_coverage(run),
        write_report_to=str(run / workspace.REPORT),
    )
    workspace.write_json(run / workspace.FINISHED, {"findings": remaining})
    if not adapters.in_use(run).has_hooks:
        text = draft.build(result, workspace.read_state(run)["report_root"])
        for name in (workspace.DRAFT, workspace.REPORT):
            (run / name).write_text(text, encoding="utf-8")
    return {**result, "next": guidance.next_step(run, "finish")}


def save(run: Path, create: bool) -> Reply:
    """Put the report in the project, once it mentions every finding."""
    state = workspace.read_state(run)
    path = run / workspace.REPORT
    if not path.is_file():
        raise AuditError("step_missing", f"Write the report to {path} first, then repeat this step.")
    remaining: list[Finding] = workspace.read_json(run / workspace.FINISHED)["findings"]
    report.require_findings(path, remaining)
    saved = report.save(state["report_root"], path, state["report_name"], create)
    (run / workspace.SAVED).touch()
    return {**saved, "next": guidance.next_step(run, "save")}


def close(run: Path, discard: bool) -> Reply:
    """Delete the temporary folder, unless it holds a report that nobody kept."""
    if (run / workspace.FINISHED).is_file() and not (run / workspace.SAVED).is_file() and not discard:
        raise AuditError(
            "report_not_saved",
            "Closing now would delete the report. Run `save` first. Only if the person refused the folder, "
            "show them the report and repeat this step with --discard.",
        )
    return {"closed": str(workspace.close(run))}
