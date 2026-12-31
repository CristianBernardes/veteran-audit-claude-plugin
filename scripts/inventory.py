#!/usr/bin/env python3
"""Describe a project without a model: languages, size, key files and available tools.

inventory.py <folder>
"""

import argparse
import os
import platform
import re
from collections import Counter
from pathlib import Path, PurePosixPath

from common.cli import AuditError, existing_folder, run
from common.git import current_commit, find_repository, output_of
from common.tools import tool_status

MAX_FILES = 20_000
MAX_FILE_BYTES = 1024 * 1024
MAX_PRIORITY_FILES = 60
HISTORY_WINDOW = ["--since=1.year", "--max-count=2000"]

LANGUAGES = {
    "Bash": "sh bash zsh", "C": "c h", "C#": "cs", "C++": "cc cpp cxx hpp hh", "Clojure": "clj cljs",
    "CSS": "css scss sass less", "Dart": "dart", "Elixir": "ex exs", "Erlang": "erl", "F#": "fs fsx",
    "Go": "go", "Groovy": "groovy", "Haskell": "hs", "HTML": "html htm", "Java": "java",
    "JavaScript": "js jsx mjs cjs", "Julia": "jl", "Kotlin": "kt kts", "Lua": "lua", "Objective-C": "m mm",
    "Pascal": "pas dpr", "Perl": "pl pm", "PHP": "php", "PowerShell": "ps1 psm1", "Python": "py", "R": "r",
    "Ruby": "rb", "Rust": "rs", "Scala": "scala", "SQL": "sql", "Svelte": "svelte", "Swift": "swift",
    "Terraform": "tf", "TypeScript": "ts tsx mts cts", "Visual Basic": "vb bas", "Vue": "vue", "Zig": "zig",
}  # fmt: skip
LANGUAGE_OF = {extension: name for name, extensions in LANGUAGES.items() for extension in extensions.split()}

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
    r"|Tests?\.\w+$",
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
    # Instructions for coding agents, which must not steer the audit.
    "agent_instructions": r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.cursorrules|copilot-instructions\.md)$"
    r"|(^|/)\.(claude|cursor)/",
}
FEATURE_PATTERNS = {name: re.compile(pattern, re.I) for name, pattern in FEATURES.items()}
MAX_FEATURE_EXAMPLES = 10

# English, Portuguese and Spanish words for the places where a mistake costs the most.
SENSITIVE = re.compile(
    r"auth|login|session|sess[ai]o|sesion|password|senha|token|crypt|permission|permiss|polic(y|ies)|admin|user|usuario"
    r"|pay|pagamento|pago|billing|invoice|fatura|factura|order|pedido|upload|webhook|route|rota|ruta|controller|handler"
    r"|middleware|api|query|repositor|migrat|config|settings",
    re.I,
)


def list_files(folder, repository):
    """Relative paths of the project's files. Git's own list respects .gitignore."""
    if repository:
        listing = output_of(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted(set(filter(None, listing.split("\0"))))
    files = []
    for parent, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in THIRD_PARTY_FOLDERS]
        files.extend((Path(parent, name).relative_to(folder)).as_posix() for name in names)
        if len(files) > MAX_FILES:
            break
    return sorted(files)


def reason_to_skip(folder, relative, versioned):
    third_party = THIRD_PARTY_FOLDERS - AMBIGUOUS_FOLDERS if versioned else THIRD_PARTY_FOLDERS
    if third_party.intersection(PurePosixPath(relative).parts[:-1]):
        return "third_party"
    if GENERATED.search(relative):
        return "generated"
    path = folder / relative
    if path.is_symlink() or not path.resolve().is_relative_to(folder):
        return "link"
    if not path.is_file():
        return "missing"
    if path.stat().st_size > MAX_FILE_BYTES:
        return "too_large"
    return None


def count_lines(path):
    """Number of lines, or None for a binary file."""
    content = path.read_bytes()
    if b"\0" in content[:8192]:
        return None
    return content.count(b"\n") + (not content.endswith(b"\n") and bool(content))


def count_changes(folder, repository):
    """How many recent commits touched each file."""
    if not repository or current_commit(folder) is None:
        return Counter()
    log = output_of(
        folder, "log", *HISTORY_WINDOW, "--no-merges", "--no-show-signature", "--no-ext-diff", "--no-renames",
        "--name-only", "--relative", "-z", "--format=",
    )  # fmt: skip
    return Counter(name.strip("\n") for name in log.split("\0") if name.strip("\n"))


def is_shallow(folder, repository):
    return bool(repository) and output_of(folder, "rev-parse", "--is-shallow-repository").strip() == "true"


def features_of(files):
    found = {}
    for name, pattern in FEATURE_PATTERNS.items():
        matches = [path for path in files if pattern.search(path)]
        found[name] = {"count": len(matches), "examples": matches[:MAX_FEATURE_EXAMPLES]}
    return found


def rank(sources):
    """Files to read first: sensitive names, then large files that change often."""
    is_test = FEATURE_PATTERNS["tests"].search
    candidates = [source for source in sources if not is_test(source["path"])]
    candidates.sort(key=lambda item: (not item["sensitive"], -(item["changes"] + 1) * item["lines"], item["path"]))
    return candidates[:MAX_PRIORITY_FILES]


def read_source(folder, relative, changes):
    """Describe a source file, or return None when its language is unknown."""
    language = LANGUAGE_OF.get(PurePosixPath(relative).suffix.lstrip(".").lower())
    if language is None:
        return None
    return {
        "path": relative,
        "language": language,
        "lines": count_lines(folder / relative),
        "changes": changes[relative],
        "sensitive": bool(SENSITIVE.search(relative)),
    }


def read_sources(folder, files, changes, versioned):
    """Return the project's own source files and how many files were left out, by reason."""
    sources, skipped = [], Counter()
    for relative in files:
        reason = reason_to_skip(folder, relative, versioned)
        if reason:
            skipped[reason] += 1
            continue
        try:
            source = read_source(folder, relative, changes)
        except OSError:
            skipped["unreadable"] += 1
            continue
        if source and source["lines"] is None:
            skipped["binary"] += 1
        elif source:
            sources.append(source)
    return sources, dict(skipped)


def summarize_languages(sources):
    languages = {}
    for source in sources:
        totals = languages.setdefault(source["language"], {"files": 0, "lines": 0})
        totals["files"] += 1
        totals["lines"] += source["lines"]
    return dict(sorted(languages.items(), key=lambda item: -item[1]["lines"]))


def inspect(target):
    folder = existing_folder(target)
    repository = find_repository(folder)
    all_files = list_files(folder, repository)
    files = all_files[:MAX_FILES]
    changes = count_changes(folder, repository)
    sources, skipped = read_sources(folder, files, changes, versioned=bool(repository))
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
        "skipped": skipped,
        "source_files": len(sources),
        "source_lines": sum(source["lines"] for source in sources),
        "languages": summarize_languages(sources),
        "features": features_of(files),
        "priority": rank(sources),
        "tools": tool_status(platform.system()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    return inspect(parser.parse_args().folder)


if __name__ == "__main__":
    run(main)
