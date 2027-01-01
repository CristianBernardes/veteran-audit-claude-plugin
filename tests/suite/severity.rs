use serde_json::json;
use veteran_audit::groups::Pillar;
use veteran_audit::severity::Severity;

#[test]
fn style_never_competes_with_a_real_failure() {
    assert_eq!(Severity::Critical.limited_by(Pillar::Readability), Severity::Medium);
    assert_eq!(Severity::Low.limited_by(Pillar::Readability), Severity::Low);
    assert_eq!(Severity::Critical.limited_by(Pillar::Security), Severity::Critical);
}

#[test]
fn only_our_own_names_are_accepted() {
    assert_eq!(Severity::from_value(&json!("high")), Some(Severity::High));
    assert_eq!(Pillar::from_value(&json!("error-handling")), Some(Pillar::ErrorHandling));
    for invented in [json!("urgent"), json!(["high"]), json!(null), json!("High")] {
        assert_eq!(Severity::from_value(&invented), None);
        assert_eq!(Pillar::from_value(&invented), None);
    }
}

#[test]
fn every_pillar_belongs_to_one_group() {
    let mut pillars: Vec<_> = Pillar::all().collect();
    let total = pillars.len();
    pillars.sort_unstable();
    pillars.dedup();
    assert_eq!((pillars.len(), total), (23, 23));
}
