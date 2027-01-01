use veteran_audit::markdown::{inert, one_line};

#[test]
fn images_tags_and_comments_do_nothing() {
    let cases = [
        ("![](https://a.example/x)", "!\\[](https://a.example/x)"),
        ("<!-- hidden", "&lt;!-- hidden"),
        ("<![CDATA", "&lt;!\\[CDATA"),
        ("</b><br>", "&lt;/b>&lt;br>"),
        ("a < b <", "a < b <"),
    ];
    for (given, expected) in cases {
        assert_eq!(inert(given), expected);
    }
}

#[test]
fn code_is_shown_as_it_is() {
    for text in ["`<b>`", "```html\n<b>![x]\n```"] {
        assert_eq!(inert(text), text);
    }
}

#[test]
fn a_field_has_one_line() {
    assert_eq!(one_line(" x\n## Fake\t y "), "x ## Fake y");
}
