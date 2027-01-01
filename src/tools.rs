//! The optional scanners and how to install each one.

use serde::{Deserialize, Serialize};

use crate::programs::find_program;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Scanner {
    Gitleaks,
    Semgrep,
    OsvScanner,
    Trivy,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct ToolStatus {
    pub name: Scanner,
    pub purpose: String,
    pub installed: bool,
    #[serde(flatten)]
    pub help: Option<InstallHelp>,
}

/// How to install a scanner. Without a command for this system, the page explains it.
#[derive(Debug, Serialize, Deserialize)]
pub struct InstallHelp {
    pub install: Option<String>,
    pub page: String,
}

impl Scanner {
    pub const ALL: [Self; 4] = [Self::Gitleaks, Self::Semgrep, Self::OsvScanner, Self::Trivy];

    /// The name of its program.
    pub fn name(self) -> &'static str {
        match self {
            Self::Gitleaks => "gitleaks",
            Self::Semgrep => "semgrep",
            Self::OsvScanner => "osv-scanner",
            Self::Trivy => "trivy",
        }
    }

    fn purpose(self) -> &'static str {
        match self {
            Self::Gitleaks => "leaked secrets",
            Self::Semgrep => "insecure code patterns",
            Self::OsvScanner => "vulnerable dependencies",
            Self::Trivy => "container and infrastructure problems",
        }
    }

    fn page(self) -> &'static str {
        match self {
            Self::Gitleaks => "https://github.com/gitleaks/gitleaks#installing",
            Self::Semgrep => "https://semgrep.dev/docs/getting-started/quickstart",
            Self::OsvScanner => "https://google.github.io/osv-scanner/installation/",
            Self::Trivy => "https://github.com/aquasecurity/trivy#get-trivy",
        }
    }

    fn install_command(self, system: &str) -> Option<String> {
        match (system, self) {
            ("Darwin", _) => Some(format!("brew install {}", self.name())),
            ("Linux", Self::Semgrep) => Some("pipx install semgrep".to_owned()),
            _ => None,
        }
    }

    pub fn status(self, system: &str, installed: bool) -> ToolStatus {
        let help = || InstallHelp { install: self.install_command(system), page: self.page().to_owned() };
        ToolStatus { name: self, purpose: self.purpose().to_owned(), installed, help: (!installed).then(help) }
    }
}

pub fn tool_status(system: &str) -> Vec<ToolStatus> {
    Scanner::ALL.map(|tool| tool.status(system, find_program(tool.name()).is_some())).into()
}
