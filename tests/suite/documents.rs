//! The documents say the same thing, in the same order, in the three languages.

use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;

const LANGUAGES: [&str; 3] = ["en", "pt-BR", "es"];
const READMES: [&str; 3] = ["README.md", "README.pt-BR.md", "README.es.md"];

static BLOCK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?ms)^```.*?^```$").unwrap());
static HEADING: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^#{1,6} ").unwrap());
static ITEM: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(?:- |\d\.|```)").unwrap());
static LINK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\]\(([^)\s]+)\)").unwrap());
static NOT_IN_ANCHOR: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[^\w\- ]").unwrap());

fn root() -> &'static Path {
    Path::new(env!("CARGO_MANIFEST_DIR"))
}

fn read(path: impl AsRef<Path>) -> String {
    fs::read_to_string(root().join(path)).unwrap()
}

/// The kind of each line, such as heading, table row or item, without its words.
fn shape(text: &str) -> Vec<String> {
    let kind = |line: &str| {
        if let Some(heading) = HEADING.find(line) {
            heading.as_str().trim().to_owned()
        } else if line.starts_with('|') {
            format!("row of {}", line.matches('|').count())
        } else if ITEM.is_match(line) {
            line[..2].replace(|letter: char| letter.is_ascii_digit(), "1")
        } else {
            if line.is_empty() { "" } else { "text" }.to_owned()
        }
    };
    BLOCK.replace_all(text, "```").lines().map(kind).collect()
}

fn anchors(text: &str) -> HashSet<String> {
    let text = BLOCK.replace_all(text, "```");
    let titles = text.lines().filter(|line| HEADING.is_match(line)).map(|line| line.trim_start_matches(['#', ' ']));
    titles.map(|title| NOT_IN_ANCHOR.replace_all(&title.to_lowercase(), "").replace(' ', "-")).collect()
}

fn names_in(folder: &Path) -> Vec<String> {
    let entries = fs::read_dir(root().join(folder)).unwrap();
    let mut names: Vec<_> = entries.map(|entry| entry.unwrap().file_name().into_string().unwrap()).collect();
    names.sort();
    names
}

fn in_language(language: &str) -> PathBuf {
    Path::new("docs").join(language)
}

#[test]
fn every_language_has_the_same_files() {
    let names = LANGUAGES.map(|language| names_in(&in_language(language)));
    assert_ne!(names[0].len(), 0);
    assert!(names.iter().all(|other| *other == names[0]), "{names:?}");
}

#[test]
fn translations_have_the_same_shape() {
    let mut groups = vec![READMES.map(PathBuf::from)];
    groups.extend(names_in(&in_language("en")).iter().map(|name| LANGUAGES.map(|one| in_language(one).join(name))));
    for [original, translations @ ..] in &groups {
        for path in translations {
            assert_eq!(shape(&read(original)), shape(&read(path)), "{}", path.display());
        }
    }
}

#[test]
fn readmes_show_the_same_commands() {
    let first_words = READMES.map(|name| {
        let text = read(name);
        let blocks = BLOCK.find_iter(&text).map(|block| {
            block.as_str().lines().map(|line| line.split(' ').next().unwrap().to_owned()).collect::<Vec<_>>()
        });
        blocks.collect::<Vec<_>>()
    });
    assert_ne!(first_words[0].len(), 0);
    assert!(first_words.iter().all(|other| *other == first_words[0]), "{first_words:?}");
}

#[test]
fn links_lead_somewhere() {
    let translated = LANGUAGES.map(in_language);
    let documents = translated.iter().flat_map(|folder| names_in(folder).into_iter().map(|name| folder.join(name)));
    for path in READMES.map(PathBuf::from).into_iter().chain(documents) {
        let text = read(&path);
        for link in LINK.captures_iter(&text).map(|found| found.extract::<1>().1[0]) {
            if link.starts_with("https://") {
                continue;
            }
            let (name, anchor) = link.split_once('#').unwrap_or((link, ""));
            let target = if name.is_empty() { path.clone() } else { path.parent().unwrap().join(name) };
            assert!(root().join(&target).exists(), "{}: {link}", path.display());
            assert!(anchor.is_empty() || anchors(&read(&target)).contains(anchor), "{}: {link}", path.display());
        }
    }
}
