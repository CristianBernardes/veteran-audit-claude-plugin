"""Checks, merges and masks the findings of every source."""

import re
from itertools import combinations
from pathlib import Path

from veteran_audit.errors import existing_folder
from veteran_audit.groups import PILLARS, STYLE_PILLARS
from veteran_audit.masking import mask
from veteran_audit.sources import load

SEVERITIES = ["critical", "high", "medium", "low"]
TEXT_FIELDS = ["title", "reason", "scenario", "fix"]
NEARBY_LINES = 3
PACKAGE = re.compile(r"Package '([^']+@[^']+)' is vulnerable")
# From the least to the most serious, so the worst opinion wins.
RATINGS = ["not_assessed", "meets", "partly_meets", "fails"]


class RejectedFindingError(Exception):
    """A finding without valid evidence. It is reported apart, never dropped in silence."""


def locate(root, name):
    """The finding's file as a path relative to the project, or None if it is not a file in it."""
    if not isinstance(name, str) or not name or "\0" in name:
        return None
    path = (root / name).resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) and path.is_file() else None


def validate_fields(finding):
    if not isinstance(finding, dict):
        raise RejectedFindingError("not_an_object")
    if finding.get("pillar") not in PILLARS:
        raise RejectedFindingError("unknown_pillar")
    if finding.get("severity") not in SEVERITIES:
        raise RejectedFindingError("unknown_severity")
    if not all(isinstance(finding.get(field), str) and finding[field].strip() for field in ("title", "reason")):
        raise RejectedFindingError("no_explanation")


def validate_place(finding, root, project_files):
    """Return the file and line of the finding after confirming that both exist."""
    file = locate(root, finding.get("file"))
    if file is None:
        raise RejectedFindingError("file_not_found")
    if file not in project_files:
        raise RejectedFindingError("not_a_project_file")  # Such as a local .env that Git ignores.
    if finding.get("whole_file"):
        return file, None  # A vulnerable package, for instance, belongs to the whole lockfile.
    line = finding.get("line")
    if not has_line(root / file, line):
        raise RejectedFindingError("line_not_found")
    return file, line


def comparable(text, ascii_only):
    text = "".join(text.split())
    return text.encode("ascii", "ignore").decode() if ascii_only else text


def line_of_quote(path, line, quote):
    """The line, close to the one given, that really holds the quoted code, or None.

    Agents copy code well and count lines badly, so the quote is the proof and the number is a hint.
    """
    content = path.read_bytes()
    text = content.decode("utf-8", errors="replace")
    # Old systems use other encodings, and each tool shows their accents in its own way.
    ascii_only = "\ufffd" in text
    lines = [comparable(item.decode("utf-8", errors="replace"), ascii_only) for item in content.splitlines()]
    wanted = comparable(next(iter(quote.strip().splitlines()), ""), ascii_only)
    nearby = range(max(1, line - NEARBY_LINES), min(len(lines), line + NEARBY_LINES) + 1)
    matches = [number for number in nearby if wanted and wanted in lines[number - 1]]
    return min(matches, key=lambda number: abs(number - line), default=None)


def validate_quote(finding, path, line):
    """Our auditors must quote the code. Scanners and partners read it by themselves."""
    if not finding.get("needs_quote"):
        return line
    quote = finding.get("quote")
    found = line_of_quote(path, line, quote) if isinstance(quote, str) and line else None
    if found is None:
        raise RejectedFindingError("quote_not_found")
    return found


def limit_severity(finding):
    severity = finding["severity"]
    is_too_high = SEVERITIES.index(severity) < SEVERITIES.index("medium")
    return "medium" if finding["pillar"] in STYLE_PILLARS and is_too_high else severity


def check(finding, root, project_files):
    """Return the finding ready for the report, or raise RejectedFindingError with the reason."""
    validate_fields(finding)
    file, line = validate_place(finding, root, project_files)
    line = validate_quote(finding, root / file, line)
    checked = {"pillar": finding["pillar"], "severity": limit_severity(finding), "file": file, "line": line}
    checked.update({field: mask(finding[field]) for field in TEXT_FIELDS if isinstance(finding.get(field), str)})
    if isinstance(finding.get("cwe"), str) and re.fullmatch(r"CWE-\d+", finding["cwe"]):
        checked["cwe"] = finding["cwe"]
    checked["sources"] = finding["sources"]
    return checked


def has_line(path, line):
    if not isinstance(line, int) or isinstance(line, bool) or line < 1:
        return False
    return line <= len(path.read_bytes().splitlines())


def same_place(first, second, distance):
    if first["file"] != second["file"]:
        return False
    if first["line"] is None or second["line"] is None:
        return first["line"] == second["line"]
    return abs(first["line"] - second["line"]) <= distance


def is_same_defect(first, second):
    """True only when it is safe to merge without reading the code."""
    if first["line"] is None:
        return same_place(first, second, 0) and first["title"] == second["title"]
    if first.get("cwe") and first.get("cwe") == second.get("cwe"):
        # One source that names two nearby lines has told two defects apart.
        from_different_sources = set(first["sources"]).isdisjoint(second["sources"])
        return same_place(first, second, NEARBY_LINES if from_different_sources else 0)
    return first["title"] == second["title"] and same_place(first, second, 0)


def join(kept, repeated):
    """Add to `kept` the sources and the details that only the repeated finding has."""
    kept["sources"] = sorted(set(kept["sources"]) | set(repeated["sources"]))
    for field in (*TEXT_FIELDS, "cwe"):
        if field in repeated:
            kept.setdefault(field, repeated[field])


def vulnerable_package(finding):
    """The package that a dependency scanner blames, such as `flask@2.0.1`, or None."""
    match = PACKAGE.search(finding["reason"]) if finding["line"] is None else None
    return match.group(1) if match else None


def group_packages(findings):
    """One finding per vulnerable package, because one update solves all of its advisories."""
    others, packages = [], {}
    for finding in findings:
        package = vulnerable_package(finding)
        if package is None:
            others.append(finding)
        else:
            packages.setdefault((finding["file"], package), []).append(finding)
    for (_, package), advisories in packages.items():
        worst = min(advisories, key=lambda item: SEVERITIES.index(item["severity"]))
        titles = [item["title"] for item in advisories]
        summary = {"title": f"{package} has {len(advisories)} known vulnerabilities", "reason": "; ".join(titles)}
        others.append({**worst, **summary, "pillar": "dependencies", "fix": f"Update {package.split('@')[0]}"})
    return others


def merge(findings):
    """Join repeated findings, keeping the most severe text and every source."""
    merged = []
    for finding in sorted(findings, key=lambda item: SEVERITIES.index(item["severity"])):
        known = next((item for item in merged if is_same_defect(item, finding)), None)
        if known is None:
            merged.append(dict(finding))
        else:
            join(known, finding)
    merged.sort(key=lambda item: (SEVERITIES.index(item["severity"]), item["file"], item["line"] or 0))
    for number, finding in enumerate(merged, start=1):
        finding["id"] = f"V{number}"
    return merged


def pairs_to_review(findings):
    """Different defects can share a line, so these pairs need someone to read the code."""
    return [
        [first["id"], second["id"]]
        for first, second in combinations(findings, 2)
        if first["line"] is not None and same_place(first, second, 0)
    ]


def consolidate(root, paths, project_files):
    root = existing_folder(root)
    accepted, rejected = [], []
    for path in paths:
        for position, finding in enumerate(load(path), start=1):
            try:
                accepted.append(check(finding, root, project_files))
            except RejectedFindingError as rejection:
                rejected.append({"source": Path(path).name, "position": position, "reason": str(rejection)})
    findings = merge(group_packages(accepted))
    return {
        "totals": {severity: sum(item["severity"] == severity for item in findings) for severity in SEVERITIES},
        "findings": findings,
        "possible_duplicates": pairs_to_review(findings),
        "rejected": rejected,
    }


def rate_pillars(answers, findings):
    """The state of each pillar. What nobody examined is never shown as good."""
    ratings = dict.fromkeys(PILLARS, "not_assessed")
    for answer in answers:
        for pillar, rating in (answer.get("pillars") or {}).items():
            if pillar in ratings and rating in RATINGS:
                ratings[pillar] = max(ratings[pillar], rating, key=RATINGS.index)
    for finding in findings:
        if ratings[finding["pillar"]] in ("not_assessed", "meets") and finding["severity"] != "low":
            ratings[finding["pillar"]] = "partly_meets"
    return ratings


def collect_notes(answers, root, field):
    """Strengths or doubts, under the same rule as the findings: the file must exist."""
    notes = [item for answer in answers for item in answer.get(field) or [] if isinstance(item, dict)]
    return [
        {"file": item["file"], "text": mask(str(item.get("text", "")))}
        for item in notes
        if locate(Path(root), item.get("file"))
    ]
