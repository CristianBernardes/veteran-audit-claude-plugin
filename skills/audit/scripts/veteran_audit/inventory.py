"""Describes a project without a model: languages, size and key files."""

from __future__ import annotations

import os
import platform
import re
from collections import Counter
from pathlib import Path, PurePosixPath

from veteran_audit.contracts import Feature, Inventory, Source
from veteran_audit.errors import AuditError, existing_folder
from veteran_audit.git import current_commit, find_repository, output_of
from veteran_audit.languages import FIRST_BYTES, language_of
from veteran_audit.masking import mask
from veteran_audit.tools import tool_status

MAX_FILES = 20_000
MAX_FILE_BYTES = 1024 * 1024
HISTORY_WINDOW = ["--since=1.year", "--max-count=2000"]

THIRD_PARTY_FOLDERS = {
    "node_modules", "bower_components", "vendor", "third_party", ".venv", "venv", "site-packages", "Pods",
    "dist", "build", "target", "out", "bin", "obj", "coverage", "__pycache__", ".git", ".next", ".nuxt",
    ".svelte-kit", ".gradle", ".terraform", ".cache",
}  # fmt: skip
# Folders that are often the project's own source when they are versioned, such as Go's `build` or a CLI's `bin`.
AMBIGUOUS_FOLDERS = {"build", "target", "out", "bin", "obj", "coverage"}

GENERATED = re.compile(r"(\.min\.(js|css)|\.bundle\.js|\.map|\.pb\.go|_pb2\.py|\.g\.dart|\.designer\.cs|\.snap)$", re.I)

# Each pattern is searched in the path relative to the project, with forward slashes.
FEATURES = {
    "manifests": r"(^|/)(package\.json|composer\.json|pyproject\.toml|requirements[\w.-]*\.txt|Pipfile|go\.mod"
    r"|Cargo\.toml|pom\.xml|build\.gradle(\.kts)?|Gemfile|mix\.exs|pubspec\.yaml|Package\.swift"
    r"|[^/]+\.(cs|fs|vb)proj)$",
    "lockfiles": r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|composer\.lock|poetry\.lock|uv\.lock"
    r"|Pipfile\.lock|go\.sum|Cargo\.lock|Gemfile\.lock|mix\.lock|pubspec\.lock|packages\.lock\.json)$",
    "tests": r"(^|/)(tests?|specs?|__tests__|testes|pruebas|e2e)/|(^|/)test_[^/]+$|[._-](test|spec)\.[^/]+$"
    r"|(?-i:Tests?\.\w+$)",
    "ci": r"^(\.github/workflows/|\.gitlab-ci\.yml$|bitbucket-pipelines\.yml$|\.circleci/|Jenkinsfile$|azure-pipelines"
    r"|\.travis\.yml$|\.woodpecker|\.forgejo/workflows/|\.gitea/workflows/)",
    "containers": r"(^|/)((Docker|Container)file[^/]*|(docker-)?compose[\w.-]*\.ya?ml)$",
    "infrastructure": r"\.tf$|(^|/)(helm|charts|k8s|kubernetes|ansible)/",
    "style_config": r"(^|/)(\.editorconfig|\.prettierrc[^/]*|prettier\.config[^/]*|\.?eslint[^/]*"
    r"|biome\.jsonc?|pint\.json"
    r"|\.php-cs-fixer[^/]*|phpstan[^/]*|ruff\.toml|\.flake8|\.pylintrc|\.golangci[^/]*|rustfmt\.toml|\.rubocop\.yml"
    r"|\.clang-format|\.pre-commit-config\.yaml)$",
    "documentation": r"(^|/)(README|CONTRIBUTING|SECURITY|ARCHITECTURE|CHANGELOG)[^/]*$",
    "decisions": r"(^|/)(adrs?|rfcs?|decisions|decisoes)/[^/]+$",
    # Lists of what the scanners must not report, written by the project under audit.
    "scanner_exclusions": r"(^|/)\.(gitleaks|semgrep)ignore$",
    # Instructions for coding agents, which must not steer the audit.
    "agent_instructions": r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.cursorrules|copilot-instructions\.md)$"
    r"|(^|/)\.(claude|cursor)/",
}
FEATURE_PATTERNS = {name: re.compile(pattern, re.I) for name, pattern in FEATURES.items()}
MAX_FEATURE_EXAMPLES = 10
# These could close the code around a name, or open a comment, in an assignment or in the report.
MARKUP = re.compile(r"[`<>]")

# English, Portuguese and Spanish words for the places where a mistake costs the most.
SENSITIVE = re.compile(
    r"auth|login|session|sess[ai]o|sesion|password|senha|token|crypt|permission|permiss|polic(y|ies)|admin|user|usuario"
    r"|pay|pagamento|pago|billing|invoice|fatura|factura|order|pedido|upload|webhook|route|rota|ruta|controller|handler"
    r"|middleware|api|query|repositor|migrat|config|settings",
    re.I,
)


class BinaryProgramError(Exception):
    """Its language is known, but there is no text to audit."""


def list_files(folder: Path, repository: Path | None) -> list[str]:
    """Relative paths of the project's files. Git's own list respects .gitignore."""
    if repository:
        listing = output_of(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted(set(filter(None, listing.split("\0"))))
    files: list[str] = []
    for parent, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in THIRD_PARTY_FOLDERS]
        files.extend((Path(parent, name).relative_to(folder)).as_posix() for name in names)
        if len(files) > MAX_FILES:
            break
    return sorted(files)


def is_unsafe_name(relative: str) -> bool:
    """Whether a name could pass for an instruction or a secret, or cannot be written in an assignment."""
    return not relative.isprintable() or bool(MARKUP.search(relative)) or mask(relative) != relative


def reason_in_the_name(relative: str, versioned: bool) -> str | None:
    if is_unsafe_name(relative):
        return "unsafe_name"
    third_party = THIRD_PARTY_FOLDERS - AMBIGUOUS_FOLDERS if versioned else THIRD_PARTY_FOLDERS
    if third_party.intersection(PurePosixPath(relative).parts[:-1]):
        return "third_party"
    if GENERATED.search(relative):
        return "generated"
    return None


def reason_to_skip(folder: Path, relative: str, versioned: bool) -> str | None:
    reason = reason_in_the_name(relative, versioned)
    if reason:
        return reason
    path = folder / relative
    if path.is_symlink() or not path.resolve().is_relative_to(folder):
        return "link"
    if not path.is_file():
        return "missing"
    if path.stat().st_size > MAX_FILE_BYTES:
        return "too_large"
    return None


def count_lines(content: bytes) -> int:
    return content.count(b"\n") + (not content.endswith(b"\n") and bool(content))


def count_changes(folder: Path, repository: Path | None) -> Counter[str]:
    """How many recent commits touched each file."""
    if not repository or current_commit(folder) is None:
        return Counter()
    try:
        log = output_of(
            folder, "log", *HISTORY_WINDOW, "--no-merges", "--no-show-signature", "--no-ext-diff", "--no-renames",
            "--name-only", "--relative", "-z", "--format=",
        )  # fmt: skip
    except AuditError:
        return Counter()  # A partial copy lacks old objects. The inventory then declares that there is no history.
    return Counter(name.strip("\n") for name in log.split("\0") if name.strip("\n"))


def is_shallow(folder: Path, repository: Path | None) -> bool:
    return bool(repository) and output_of(folder, "rev-parse", "--is-shallow-repository").strip() == "true"


def features_of(files: list[str]) -> dict[str, Feature]:
    found: dict[str, Feature] = {}
    for name, pattern in FEATURE_PATTERNS.items():
        matches = [path for path in files if pattern.search(path)]
        found[name] = {"count": len(matches), "examples": matches[:MAX_FEATURE_EXAMPLES]}
    return found


def is_test(path: str) -> bool:
    return bool(FEATURE_PATTERNS["tests"].search(path))


def read_source(folder: Path, relative: str, changes: Counter[str]) -> Source | None:
    """Describe a source file, or return None when it is not code. A compiled program raises BinaryProgramError."""
    content = (folder / relative).read_bytes()
    start = content[:FIRST_BYTES]
    language = language_of(relative, start)
    if language is None or not content:
        return None
    if b"\0" in start:
        # An image or an archive is not a program that could not be read.
        if language.startswith("Other"):
            return None
        raise BinaryProgramError
    return {
        "path": relative,
        "language": language,
        "lines": count_lines(content),
        "changes": changes[relative],
        "sensitive": bool(SENSITIVE.search(relative)),
    }


def read_sources(folder: Path, own_files: list[str], changes: Counter[str]) -> tuple[list[Source], Counter[str]]:
    """Return the source files and how many could not be read, by reason."""
    sources: list[Source] = []
    skipped: Counter[str] = Counter()
    for relative in own_files:
        try:
            source = read_source(folder, relative, changes)
        except OSError:
            skipped["unreadable"] += 1
        except BinaryProgramError:
            skipped["binary"] += 1
        else:
            if source:
                sources.append(source)
    return sources, skipped


def summarize_languages(sources: list[Source]) -> dict[str, dict[str, int]]:
    languages: dict[str, dict[str, int]] = {}
    for source in sources:
        totals = languages.setdefault(source["language"], {"files": 0, "lines": 0})
        totals["files"] += 1
        totals["lines"] += source["lines"]
    return dict(sorted(languages.items(), key=lambda item: -item[1]["lines"]))


def inspect(target: str | Path) -> Inventory:
    folder = existing_folder(target)
    repository = find_repository(folder)
    all_files = list_files(folder, repository)
    files = all_files[:MAX_FILES]
    reasons = {path: reason_to_skip(folder, path, versioned=bool(repository)) for path in files}
    own_files = [path for path, reason in reasons.items() if reason is None]
    changes = count_changes(folder, repository)
    sources, unread = read_sources(folder, own_files, changes)
    if not sources:
        raise AuditError("no_source_code", "No source code was found in this folder.")
    return {
        "path": str(folder),
        "commit": current_commit(folder) if repository else None,
        "versioned": bool(repository),
        # A shallow copy has one commit, so its change counts say nothing.
        "has_history": bool(changes) and not is_shallow(folder, repository),
        "system": platform.system(),
        "files": len(files),
        "truncated": len(all_files) > MAX_FILES,
        "skipped": dict(Counter(filter(None, reasons.values())) + unread),
        "source_files": len(sources),
        "source_lines": sum(source["lines"] for source in sources),
        "languages": summarize_languages(sources),
        "features": features_of([path for path, reason in reasons.items() if reason in (None, "too_large")]),
        "sources": sources,
        "project_files": own_files,
        "tools": tool_status(platform.system()),
    }
