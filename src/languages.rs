//! Recognizes source code by exclusion, so that a language too old or too new for any list still counts.

use std::collections::{HashMap, HashSet};
use std::path::Path;
use std::sync::LazyLock;

use regex::Regex;
use regex::bytes::Regex as BytesRegex;

#[rustfmt::skip]
const LANGUAGES: &[(&str, &str)] = &[
    ("ABAP", "abap"), ("Ada", "adb ads ada"), ("Apex or Visual Basic", "cls"), ("Assembly", "asm s hlasm"),
    ("Astro", "astro"), ("Bash", "sh bash zsh ksh"), ("Batch", "bat cmd"), ("C", "c h"), ("C#", "cs"),
    ("C++", "cc cpp cxx hpp hh"), ("Clojure", "clj cljs"), ("COBOL", "cbl cob cobol cpy"), ("ColdFusion", "cfm cfc"),
    ("Crystal", "cr"), ("CSS", "css scss sass less"), ("CUDA", "cu cuh"), ("Dart", "dart"), ("Elixir", "ex exs"),
    ("Elm", "elm"), ("Erlang", "erl"), ("F#", "fs fsx"), ("Fortran", "f f77 f90 f95 f03 f08 for"), ("GDScript", "gd"),
    ("Gleam", "gleam"), ("Go", "go"), ("GraphQL", "graphql gql"), ("Groovy", "groovy"), ("Haskell", "hs"),
    ("HTML", "html htm"), ("Informix 4GL", "4gl"), ("Java", "java"), ("JavaScript", "js jsx mjs cjs"), ("JCL", "jcl"),
    ("JSP", "jsp"), ("Julia", "jl"), ("Kotlin", "kt kts"), ("Lisp", "lisp lsp cl el"), ("Lua", "lua"),
    ("Mojo", "mojo"), ("Move", "move"), ("Nim", "nim"), ("Nix", "nix"), ("Objective-C or MATLAB", "m mm"),
    ("OCaml", "ml mli"), ("Pascal", "pas dpr pp"), ("Perl", "pl pm"), ("PHP", "php phtml"), ("PL/I", "pli pl1"),
    ("PL/SQL", "pks pkb plsql"), ("PowerShell", "ps1 psm1"), ("Progress", "p w"), ("Prolog", "pro"),
    ("Protocol Buffers", "proto"), ("Python", "py"), ("R", "r"), ("Racket", "rkt"), ("REXX", "rexx rex"),
    ("RPG", "rpg rpgle sqlrpgle clle clp"), ("Ruby", "rb"), ("Rust", "rs"), ("Scala", "scala"), ("Scheme", "scm"),
    ("Smalltalk", "st"), ("Solidity", "sol"), ("SQL", "sql"), ("Svelte", "svelte"), ("Swift", "swift"),
    ("Tcl", "tcl"), ("Terraform", "tf"), ("TypeScript", "ts tsx mts cts"), ("V or Verilog", "v sv"),
    ("VHDL", "vhd vhdl"), ("Visual Basic", "vb bas frm vbs"), ("Vue", "vue"), ("Vyper", "vy"), ("xBase", "prg"),
    ("Zig", "zig"),
];

/// Extensions of documents, data, settings, projects, translations, keys, drawings, leftovers and descriptions.
const NOT_CODE: &[&str] = &[
    "txt text md mdx markdown rst adoc asciidoc org tex rtf ipynb",
    "csv tsv psv dat json json5 jsonc jsonl ndjson geojson xml xsd xsl xslt dtd plist ics vcf srt vtt sarif",
    "yaml yml toml ini cfg conf config cnf properties env editorconfig service timer desktop",
    "iml sln csproj fsproj vbproj vcxproj props targets gradle mod sum lock lockb",
    "po pot mo strings resx xlf arb",
    "pem key crt cer csr pub asc sig",
    "svg eps ps",
    "log out err bak old orig tmp swp stub example sample template tmpl dist map snap patch diff",
    "feature http rest",
];

static LANGUAGE_OF: LazyLock<HashMap<&str, &str>> = LazyLock::new(|| {
    LANGUAGES.iter().flat_map(|(name, extensions)| extensions.split(' ').map(move |one| (one, *name))).collect()
});
static NOT_CODE_EXTENSIONS: LazyLock<HashSet<&str>> =
    LazyLock::new(|| NOT_CODE.iter().flat_map(|extensions| extensions.split(' ')).collect());
static NOT_CODE_NAMES: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)^(LICEN[SC]E|COPYING|NOTICE|README|CHANGELOG|AUTHORS|Dockerfile|Containerfile)")
        .expect("valid pattern")
});
static SHEBANG: LazyLock<BytesRegex> = LazyLock::new(|| {
    BytesRegex::new(r"(?-u)^#!.*?\b(bash|dash|ksh|zsh|sh|python|perl|ruby|node|php|lua|tclsh|rexx|awk)[\d.]*\b")
        .expect("valid pattern")
});
static COBOL: LazyLock<BytesRegex> =
    LazyLock::new(|| BytesRegex::new(r"(?i-u)\b(IDENTIFICATION|ID)\s+DIVISION\b").expect("valid pattern"));
static JCL: LazyLock<BytesRegex> =
    LazyLock::new(|| BytesRegex::new(r"(?m-u)^//\S+\s+(JOB|EXEC|PROC|DD)\b").expect("valid pattern"));
/// How much of a file is enough to recognize it.
pub const FIRST_BYTES: usize = 8192;
const MAX_EXTENSION: usize = 12;

/// Mainframe sources are often exported with no extension, and scripts name their program in the first line.
fn language_without_extension(start: &[u8]) -> Option<String> {
    if COBOL.is_match(start) {
        return Some("COBOL".to_owned());
    }
    if JCL.is_match(start) {
        return Some("JCL".to_owned());
    }
    let program = SHEBANG.captures(start)?.get(1)?;
    Some(format!("Script ({})", String::from_utf8_lossy(program.as_bytes())))
}

/// The language of a file, or None when it is not code. `start` holds its first bytes.
pub fn language_of(relative: &str, start: &[u8]) -> Option<String> {
    let path = Path::new(relative);
    let name = path.file_name()?.to_str()?;
    let extension = path.extension().and_then(|text| text.to_str()).unwrap_or_default().to_lowercase();
    if let Some(language) = LANGUAGE_OF.get(extension.as_str()) {
        return Some((*language).to_owned());
    }
    if extension.is_empty() || name.starts_with('.') {
        return language_without_extension(start);
    }
    // A numeric suffix is a version or a manual page, not a language.
    let is_a_number = extension.bytes().all(|byte| byte.is_ascii_digit());
    if NOT_CODE_NAMES.is_match(name) || NOT_CODE_EXTENSIONS.contains(extension.as_str()) || is_a_number {
        return None;
    }
    Some(if is_plain(&extension) { format!("Other (.{extension})") } else { "Other".to_owned() })
}

/// The project chooses its extensions, and a sentence must not reach the session as the name of a language.
fn is_plain(extension: &str) -> bool {
    let allowed = |byte: u8| byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"_+#-".contains(&byte);
    extension.len() <= MAX_EXTENSION && extension.bytes().all(allowed)
}
