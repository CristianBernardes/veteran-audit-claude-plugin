use std::path::Path;

use veteran_audit::paths::{existing_folder, expand_home, resolve, without_parents};

use crate::support::Project;

#[test]
fn follows_every_link_before_going_up() {
    let project = Project::new();
    project.write("a/b/c/file", "x");
    project.link("deep", &project.root.join("a/b/c"));
    project.link("relative", Path::new("a/./b"));
    assert_eq!(resolve(&project.root.join("deep/../new")).unwrap(), project.root.join("a/b/new"));
    assert_eq!(resolve(&project.root.join("relative/c/file")).unwrap(), project.root.join("a/b/c/file"));
    assert_eq!(without_parents(&project.root.join("deep/../new")), project.root.join("new"));
}

#[test]
fn a_link_shows_that_it_leaves_the_project() {
    let project = Project::new();
    project.link("out", &project.outside());
    assert_eq!(resolve(&project.root.join("out/key")).unwrap(), project.outside().join("key"));
}

#[test]
fn what_does_not_exist_is_kept() {
    let project = Project::new();
    assert_eq!(resolve(&project.root.join("no/such/../file")).unwrap(), project.root.join("no/file"));
    assert_eq!(resolve(Path::new("/../..")).unwrap(), Path::new("/"));
}

#[test]
fn a_link_to_itself_is_an_error() {
    let project = Project::new();
    project.link("loop", Path::new("loop"));
    assert!(resolve(&project.root.join("loop")).is_err());
}

#[test]
fn only_an_existing_folder_is_accepted() {
    let project = Project::new();
    let file = project.write("file", "x");
    for path in [file.to_str().unwrap(), "/no/such/folder", "loop"] {
        assert_eq!(existing_folder(path).unwrap_err().code, "folder_not_found");
    }
    assert_eq!(existing_folder(project.root.to_str().unwrap()).unwrap(), project.root);
}

#[test]
fn only_the_persons_own_home_is_expanded() {
    assert!(expand_home("~/x").unwrap().is_absolute());
    assert_eq!(expand_home("a~b").unwrap(), Path::new("a~b"));
    assert_eq!(expand_home("~root/x").unwrap_err().code, "unsupported_path");
}
