//! The groups of pillars, and how strong the model that reads each one must be.

use clap::ValueEnum;
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Pillar {
    Solid,
    DesignPatterns,
    Yagni,
    Separation,
    Domain,
    Consistency,
    CleanCode,
    Dry,
    Kiss,
    Readability,
    Typing,
    Formatting,
    ErrorHandling,
    Performance,
    Dependencies,
    Compatibility,
    Logging,
    Tests,
    Regression,
    Refactoring,
    Documentation,
    Decisions,
    Security,
}

/// How strong the model must be.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Level {
    Light,
    Medium,
    Strongest,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, ValueEnum)]
pub enum Group {
    Architecture,
    Code,
    Robustness,
    Confidence,
    Security,
}

impl Group {
    pub const ALL: [Self; 5] = [Self::Architecture, Self::Code, Self::Robustness, Self::Confidence, Self::Security];

    pub fn name(self) -> &'static str {
        match self {
            Self::Architecture => "architecture",
            Self::Code => "code",
            Self::Robustness => "robustness",
            Self::Confidence => "confidence",
            Self::Security => "security",
        }
    }

    pub fn level(self) -> Level {
        if self == Self::Confidence { Level::Light } else { Level::Medium }
    }

    pub fn pillars(self) -> &'static [Pillar] {
        use Pillar::{
            CleanCode, Compatibility, Consistency, Decisions, Dependencies, DesignPatterns, Documentation, Domain, Dry,
            ErrorHandling, Formatting, Kiss, Logging, Performance, Readability, Refactoring, Regression, Security,
            Separation, Solid, Tests, Typing, Yagni,
        };
        match self {
            Self::Architecture => &[Solid, DesignPatterns, Yagni, Separation, Domain, Consistency],
            Self::Code => &[CleanCode, Dry, Kiss, Readability, Typing, Formatting],
            Self::Robustness => &[ErrorHandling, Performance, Dependencies, Compatibility, Logging],
            Self::Confidence => &[Tests, Regression, Refactoring, Documentation, Decisions],
            Self::Security => &[Security],
        }
    }
}

impl Pillar {
    pub fn all() -> impl Iterator<Item = Self> {
        Group::ALL.into_iter().flat_map(Group::pillars).copied()
    }

    /// The pillar that a model named, or None when it invented one.
    pub fn from_value(value: &Value) -> Option<Self> {
        Self::deserialize(value).ok()
    }

    pub fn is_style(self) -> bool {
        matches!(
            self,
            Self::DesignPatterns
                | Self::Yagni
                | Self::Consistency
                | Self::CleanCode
                | Self::Kiss
                | Self::Readability
                | Self::Formatting
                | Self::Documentation
        )
    }
}
