//! How serious a finding is, and the most that each kind of pillar can reach.

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::groups::Pillar;

/// From the worst to the mildest, so that sorting puts the worst first.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Severity {
    Critical,
    High,
    Medium,
    Low,
}

impl Severity {
    pub const ALL: [Self; 4] = [Self::Critical, Self::High, Self::Medium, Self::Low];

    /// The severity that a model or a tool gave, or None when it is not one of ours.
    pub fn from_value(value: &Value) -> Option<Self> {
        Self::deserialize(value).ok()
    }

    pub fn is_serious(self) -> bool {
        matches!(self, Self::Critical | Self::High)
    }

    /// A matter of style never competes with a real failure, whoever judged it.
    #[must_use]
    pub fn limited_by(self, pillar: Pillar) -> Self {
        if pillar.is_style() && self.is_serious() { Self::Medium } else { self }
    }
}
