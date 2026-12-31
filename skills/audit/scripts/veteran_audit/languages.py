"""Recognizes source code by exclusion, so that a language too old or too new for any list still counts."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

LANGUAGES = {
    "ABAP": "abap", "Ada": "adb ads ada", "Apex or Visual Basic": "cls", "Assembly": "asm s hlasm", "Astro": "astro",
    "Bash": "sh bash zsh ksh", "Batch": "bat cmd", "C": "c h", "C#": "cs", "C++": "cc cpp cxx hpp hh",
    "Clojure": "clj cljs", "COBOL": "cbl cob cobol cpy", "ColdFusion": "cfm cfc", "Crystal": "cr",
    "CSS": "css scss sass less", "CUDA": "cu cuh", "Dart": "dart", "Elixir": "ex exs", "Elm": "elm", "Erlang": "erl",
    "F#": "fs fsx", "Fortran": "f f77 f90 f95 f03 f08 for", "GDScript": "gd", "Gleam": "gleam", "Go": "go",
    "GraphQL": "graphql gql", "Groovy": "groovy", "Haskell": "hs", "HTML": "html htm", "Informix 4GL": "4gl",
    "Java": "java", "JavaScript": "js jsx mjs cjs", "JCL": "jcl", "JSP": "jsp", "Julia": "jl", "Kotlin": "kt kts",
    "Lisp": "lisp lsp cl el", "Lua": "lua", "Mojo": "mojo", "Move": "move", "Nim": "nim", "Nix": "nix",
    "Objective-C or MATLAB": "m mm", "OCaml": "ml mli", "Pascal": "pas dpr pp", "Perl": "pl pm", "PHP": "php phtml",
    "PL/I": "pli pl1", "PL/SQL": "pks pkb plsql", "PowerShell": "ps1 psm1", "Progress": "p w", "Prolog": "pro",
    "Protocol Buffers": "proto", "Python": "py", "R": "r", "Racket": "rkt", "REXX": "rexx rex",
    "RPG": "rpg rpgle sqlrpgle clle clp", "Ruby": "rb", "Rust": "rs", "Scala": "scala", "Scheme": "scm",
    "Smalltalk": "st", "Solidity": "sol", "SQL": "sql", "Svelte": "svelte", "Swift": "swift", "Tcl": "tcl",
    "Terraform": "tf", "TypeScript": "ts tsx mts cts", "V or Verilog": "v sv", "VHDL": "vhd vhdl",
    "Visual Basic": "vb bas frm vbs", "Vue": "vue", "Vyper": "vy", "xBase": "prg", "Zig": "zig",
}  # fmt: skip
LANGUAGE_OF = {extension: name for name, extensions in LANGUAGES.items() for extension in extensions.split()}

NOT_CODE_KINDS = {
    "documents": "txt text md mdx markdown rst adoc asciidoc org tex rtf ipynb",
    "data": "csv tsv psv dat json json5 jsonc jsonl ndjson geojson xml xsd xsl xslt dtd plist ics vcf srt vtt sarif",
    "settings": "yaml yml toml ini cfg conf config cnf properties env editorconfig service timer desktop",
    "projects": "iml sln csproj fsproj vbproj vcxproj props targets gradle mod sum lock lockb",
    "translations": "po pot mo strings resx xlf arb",
    "keys": "pem key crt cer csr pub asc sig",
    "drawings": "svg eps ps",
    "leftovers": "log out err bak old orig tmp swp stub example sample template tmpl dist map snap patch diff",
    "descriptions": "feature http rest",
}
NOT_CODE = {extension for extensions in NOT_CODE_KINDS.values() for extension in extensions.split()}
NOT_CODE_NAMES = re.compile(r"(LICEN[SC]E|COPYING|NOTICE|README|CHANGELOG|AUTHORS|Dockerfile|Containerfile)", re.I)
SHEBANG = re.compile(rb"#!.*?\b(bash|dash|ksh|zsh|sh|python|perl|ruby|node|php|lua|tclsh|rexx|awk)[\d.]*\b")
COBOL = re.compile(rb"\b(IDENTIFICATION|ID)\s+DIVISION\b", re.I)
JCL = re.compile(rb"^//\S+\s+(JOB|EXEC|PROC|DD)\b", re.M)
FIRST_BYTES = 8192
# The project chooses its extensions, and a sentence must not reach the session as the name of a language.
PLAIN_EXTENSION = re.compile(r"[a-z0-9_+#-]{1,12}")


def language_without_extension(start: bytes) -> str | None:
    """Mainframe sources are often exported with no extension, and scripts name their program in the first line."""
    if COBOL.search(start):
        return "COBOL"
    if JCL.search(start):
        return "JCL"
    shebang = SHEBANG.match(start)
    return f"Script ({shebang.group(1).decode()})" if shebang else None


def language_of(relative: str, start: bytes) -> str | None:
    """The language of a file, or None when it is not code. `start` holds its first bytes."""
    path = PurePosixPath(relative)
    extension = path.suffix.lstrip(".").lower()
    if extension in LANGUAGE_OF:
        return LANGUAGE_OF[extension]
    if not extension or path.name.startswith("."):
        return language_without_extension(start)
    if NOT_CODE_NAMES.match(path.name):
        return None
    # A numeric suffix is a version or a manual page, not a language.
    if extension in NOT_CODE or extension.isdigit():
        return None
    return f"Other (.{extension})" if PLAIN_EXTENSION.fullmatch(extension) else "Other"
